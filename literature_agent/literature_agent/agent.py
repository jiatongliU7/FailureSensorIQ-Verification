"""Bounded retrieval → extraction → synthesis → auditable report pipeline."""
from copy import deepcopy
from datetime import datetime, timezone
import json
import time
from threading import BoundedSemaphore
from uuid import uuid4
from .config import Settings
from .core import SCHEMA, digest, make_messages, retrieve, validate_decision, write_report
from .documents import chunks, pdf_document, read_corpus, deduplicate
from .runtime import ToolRegistry, RunContext
from .planning import followup_queries
from .models import CachedModel, HTTPModel
from .sources import SearchEngine
from .storage import Store
from .transport import fetch_public_pdf
from .requirements import RequirementRegistry
from .simulator import adapt_simulation
from .concurrency import ordered_batch


def normalize_claim(value):
    if isinstance(value, str): value = {'claim': value}
    if not isinstance(value, dict): raise ValueError('claim must be text or an object')
    # Explicit allowlist prevents gold labels and evaluation annotations entering prompts.
    result = {}
    for key in ('claim', 'asset', 'fault', 'sensor', 'conditions', 'question_id'):
        val = value.get(key, '')
        if not isinstance(val, str) or len(val) > 4000:
            raise ValueError(key + ' must be text of at most 4000 characters')
        result[key] = val.strip()
    if not result['claim']: raise ValueError('A precise claim is required; asset/fault/sensor alone is not a proposition')
    return result


def plan_queries(claim, limit):
    structured = ' '.join(claim[k] for k in ('asset', 'fault', 'sensor')).strip()
    candidates = [structured or claim['claim'], claim['claim']]
    if structured: candidates.append(structured + ' ' + claim['conditions'])
    return list(dict.fromkeys(q.strip() for q in candidates if q.strip()))[:limit]


class LiteratureAgent:
    def __init__(self, settings=None, *, model=None, providers=None):
        self.settings = settings or Settings.load()
        self.settings.validate()
        self.requirement_registry = RequirementRegistry(self.settings.requirements_path)
        self.store = Store(self.settings.data_dir)
        docs = [d for path in self.settings.corpus_paths for d in read_corpus(path)]
        self.search_engine = SearchEngine(self.settings, self.store, docs, providers)
        if model is None and self.settings.model_backend != 'none': model = HTTPModel(self.settings)
        self.model = CachedModel(model, self.store, self.settings.model_cache,
                                 call_gate=BoundedSemaphore(self.settings.max_model_concurrency)) if model else None
        self.tools = ToolRegistry()
        self.tools.register('search_literature', self.search_engine.search)
        self.tools.register('plan_followup', followup_queries)
        def limited_pdf(*args, **kwargs):
            with self.search_engine.call_gate:
                return fetch_public_pdf(*args, **kwargs)
        self.tools.register('fetch_fulltext', limited_pdf)
        if self.model:
            self.tools.register('judge_evidence', self.model.generate)
            self.tools.register('extract_parameters', self.model.generate)

    def requirements(self, relation, *, simulation_config=None):
        """Describe main's request contract and the separate literature checklist."""
        return self.requirement_registry.plan(relation, simulation_config=simulation_config)

    def prepare_simulation(self, relation, *, dry_run=False, simulation_config=None):
        """Prepare simulator input from a raw relation; does not produce a relation verdict."""
        from .preparation import prepare_simulation
        with self.store.session():
            return prepare_simulation(self, relation, dry_run=dry_run, simulation_config=simulation_config)

    def search(self, query):
        if not isinstance(query, str) or not query.strip() or len(query) > 4000:
            raise ValueError('query must contain 1–4000 characters')
        docs, trace = self.search_engine.search([query])
        return {'documents': docs, 'trace': trace}

    def verify(self, value, *, dry_run=False):
        if type(dry_run) is not bool: raise ValueError('dry_run must be boolean')
        claim = normalize_claim(value)
        with self.store.session():
            run = RunContext(self.store, uuid4().hex, claim, self.settings)
            try:
                return self._run_loop(claim, dry_run, run)
            except Exception as exc:
                run.finish('failed', type(exc).__name__)
                raise

    def _run_loop(self, claim, dry_run, run):
        start = time.perf_counter()
        cfg = self.settings
        candidates, used, reports, rounds = [], [], [], []
        all_traces = []
        search_seconds = 0.0
        queries = plan_queries(claim, min(cfg.max_queries, cfg.max_total_queries))
        stop_reason = 'round_limit'
        report = None
        for index in range(cfg.max_search_rounds):
            run.state['round'] = index + 1
            run.emit('round_started', round=index+1, queries=queries)
            old_fingerprints = {digest([d['id'], d['content_sha256']]) for d in candidates}
            tick = time.perf_counter()
            fresh, traces = self.tools.call(run, 'search_literature', queries)
            search_seconds += time.perf_counter()-tick
            used.extend(queries)
            candidates = deduplicate(candidates + fresh)
            new_fingerprints = {digest([d['id'], d['content_sha256']]) for d in candidates}
            all_traces.extend(traces)
            record = {'round': index+1, 'queries': queries, 'new_documents': len(new_fingerprints-old_fingerprints),
                      'search_trace': traces}
            rounds.append(record)
            run.emit('search_observed', round=index+1, new_documents=record['new_documents'],
                     provider_errors=sum('error' in t for t in traces))
            if report is not None and not (new_fingerprints-old_fingerprints):
                stop_reason = 'search_error' if any('error' in t for t in traces) else 'no_new_documents'
                break
            remaining = cfg.max_model_calls-run.state['model_calls']
            report = self._verify_round(claim, dry_run=dry_run, run=run, queries=used,
                                        docs=candidates, search_trace=all_traces, call_budget=remaining)
            reports.append(report)
            self.store.put('checkpoint', run.run_id, report)
            record.update(status=report['status'], verdict=report['verdict'], model_calls=len(report['model_calls']))
            run.emit('round_evaluated', round=index+1, status=report['status'], verdict=report['verdict'])
            # Every previous round remains evidence: never erase an earlier contradiction.
            stances = {e['stance'] for r in reports for e in r['evidence']}
            stances.update(e['stance'] for r in reports for e in (r.get('synthesis') or {}).get('evidence', []))
            conflict = {'SUPPORTS', 'CONTRADICTS'} <= stances
            if report['status'] == 'partial_error':
                stop_reason = 'execution_error'; break
            if dry_run or self.model is None:
                stop_reason = 'dry_run'; break
            if report['verdict'] != 'INCONCLUSIVE' and not conflict:
                stop_reason = 'conclusive_evidence'; break
            if index+1 >= cfg.max_search_rounds:
                stop_reason = 'round_limit'; break
            if cfg.max_model_calls-run.state['model_calls'] < 2:
                stop_reason = 'model_budget'; break
            query_budget = min(cfg.max_queries, cfg.max_total_queries-len(used))
            if query_budget <= 0:
                stop_reason = 'query_budget'; break
            planning_input = {**report, 'evidence': [e for r in reports for e in r['evidence']]}
            plan = self.tools.call(run, 'plan_followup', claim, planning_input, used, query_budget)
            record['followup_plan'] = plan
            run.emit('followup_planned', **plan)
            queries = plan['queries']
            if not queries:
                stop_reason = 'no_new_queries'; break

        # At least one round always evaluates (positive configuration limits).
        report = dict(report)
        calls = [c for r in reports for c in r['model_calls']]
        evidence = {e['evidence_id']: e for r in reports for e in r['evidence']}
        report['evidence'] = list(evidence.values())
        report['extractions'] = [e for r in reports for e in r['extractions']]
        report['fulltext_trace'] = [e for r in reports for e in r['fulltext_trace']]
        report['limitations'] = list(dict.fromkeys(x for r in reports for x in r['limitations']))
        errors = [e for r in reports for e in r['errors'] if e['stage'] != 'search']
        errors.extend(dict(stage='search', **e) for e in all_traces if 'error' in e)
        report.update(errors=errors, validation_errors=[e['error'] for e in errors])
        all_stances = {e['stance'] for e in evidence.values()}
        all_stances.update(e['stance'] for r in reports for e in (r.get('synthesis') or {}).get('evidence', []))
        if {'SUPPORTS', 'CONTRADICTS'} <= all_stances:
            report['verdict'] = 'INCONCLUSIVE'
            report['reason'] = 'Conflicting evidence across rounds requires manual review of operating conditions.'
            report['limitations'].append('Earlier supporting and contradictory evidence is retained across rounds.')
        if errors:
            report.update(status='partial_error', verdict='INCONCLUSIVE', reason='Retrieval or verification failed; no conclusive verdict accepted.')
        report['retrieved_documents'] = deduplicate([d for r in reports for d in r['retrieved_documents']])
        report['demo_only'] = any(r['demo_only'] for r in reports)
        report['model_calls'] = calls
        report['queries'], report['search_trace'] = used, all_traces
        report['rounds'], report['stop_reason'] = rounds, stop_reason
        report['round_syntheses'] = [r['synthesis'] for r in reports]
        report['schema_version'] = '3'
        report['provenance']['prompt_version'] = 'independent-literature-loop-v3'
        report['provenance']['corpus_sha256'] = digest(candidates)
        report['source_independence']['distinct_publications'] = len({e['doc_id'] for e in evidence.values()})
        report['source_independence']['curated_study_groups'] = sorted({str(e['study_group']) for e in evidence.values() if e.get('study_group')})
        report['simulation_handoff']['evidence_conditions'] = [{'evidence_id': e['evidence_id'], 'conditions': e['conditions']} for e in evidence.values()]
        def total(key):
            values = [c.get('usage', {}).get(key) for c in calls]
            return sum(values) if all(v is not None for v in values) else None
        report['metrics'].update(search_cache_hits=sum(t.get('cached', False) for t in all_traces),
                                 retrieval_seconds=search_seconds, total_seconds=time.perf_counter()-start,
            model_calls=len(calls), model_cache_hits=sum(c.get('cached', False) for c in calls),
            input_tokens=total('input_tokens'), output_tokens=total('output_tokens'), cost_usd=total('cost_usd'),
            search_rounds=len(rounds), queries=len(used))
        report['trace_id'] = run.run_id
        if stop_reason in ('model_budget', 'query_budget', 'round_limit', 'no_new_documents', 'no_new_queries'):
            report['limitations'].append('Search stopped at ' + stop_reason + '; this does not establish absence of contradictory literature.')
        for item in evidence.values(): self.store.put('evidence', item['evidence_id'], item)
        self.store.put('report', run.run_id, report)
        write_report(report, self.store.directory / run.run_id)
        run.finish(report['status'], stop_reason)
        return report

    def _fulltext(self, run, doc):
        cfg = self.settings
        url = doc['pdf_url']

        def fetch():
            data, final_url = self.tools.call(run, 'fetch_fulltext', url, timeout=cfg.search_timeout,
                                              max_bytes=cfg.max_pdf_bytes)
            return pdf_document(data, doc['title'], final_url, cfg.max_pdf_pages)

        return self.store.get_or_compute('pdf-v1', [url, cfg.max_pdf_pages], cfg.search_ttl_seconds, fetch)

    def _verify_round(self, claim, *, dry_run, run, queries, docs, search_trace, call_budget, prior_evidence=()):
        start = time.perf_counter()
        cfg = self.settings
        retrieval_seconds = 0.0
        errors = [dict(stage='search', **e) for e in search_trace if 'error' in e]
        selected = retrieve(' '.join(queries), docs, cfg.top_k)
        fulltext_trace = []
        for index, doc in enumerate(selected):
            if cfg.fetch_fulltext and doc.get('pdf_url'):
                try:
                    full, cached = self._fulltext(run, doc)
                    selected[index] = {**doc, **{k: v for k, v in full.items() if k not in ('id', 'url', 'title')}, 'fulltext_url': full['url']}
                    fulltext_trace.append({'doc_id': doc['id'], 'cached': cached, 'status': 'extracted'})
                except Exception as exc:
                    fulltext_trace.append({'doc_id': doc['id'], 'status': 'failed', 'error': type(exc).__name__})
        usable = [d for d in selected if d['sentences'] and not d.get('retracted')]
        run_id = run.run_id
        calls, evidence, extractions = [], [], []
        final = None
        limitations = ['Conclusions apply only to retrieved excerpts. Citation checks do not independently verify semantic entailment or publication authenticity.',
                        'Distinct publications are not automatically independent studies; source independence requires review.']
        if any(d.get('retracted') for d in selected): limitations.append('Retracted candidates were excluded from evidence.')
        if any(not d['sentences'] for d in selected): limitations.append('Some candidates have metadata only and cannot support a verdict.')
        if any(e['status'] == 'failed' for e in fulltext_trace): limitations.append('Some full texts could not be fetched; available abstracts were used.')
        if any(d.get('extraction_truncated') for d in selected): limitations.append('PDF page limit reached; only a partial document was read.')
        conditions = json.dumps({k: claim[k] for k in ('asset', 'fault', 'sensor', 'conditions')}, ensure_ascii=False)

        def infer(stage, chunk_docs):
            messages = make_messages(claim['claim'], conditions, chunk_docs, cfg.max_context_chars)
            tick = time.perf_counter()
            try:
                run.model_call()
                schema = SCHEMA
                if cfg.constrain_document_ids:
                    schema = deepcopy(SCHEMA)
                    doc_id = schema['properties']['evidence']['items']['properties']['doc_id']
                    doc_id['enum'] = [doc['id'] for doc in chunk_docs]
                completion = self.tools.call(run, 'judge_evidence', messages, schema)
            except Exception as exc:
                calls.append({'stage': stage, 'seconds': time.perf_counter()-tick, 'error': type(exc).__name__, 'usage': {}})
                raise
            decision = validate_decision(completion.text, chunk_docs)
            calls.append({'stage': stage, 'seconds': time.perf_counter()-tick, 'cached': completion.cached,
                          'usage': completion.usage, 'prompt_sha256': digest(messages),
                          'messages': messages, 'raw_model_output': completion.text})
            if decision['validation_errors']:
                errors.append({'stage': stage, 'error': 'invalid_model_output', 'details': decision['validation_errors']})
            return decision

        status, verdict, reason = 'completed', 'INCONCLUSIVE', 'No sufficient evidence to accept a conclusive verdict.'
        if not usable:
            status, reason = 'no_evidence', 'No usable text retrieved. This does not refute the claim.'
        elif dry_run or self.model is None:
            status, reason = 'dry_run', 'Retrieval only; no model judgement was performed.'
        else:
            budget_exhausted = False
            for doc in usable:
                all_chunks = chunks(doc, cfg.chunk_chars)
                chosen = retrieve(' '.join(queries), all_chunks, cfg.chunks_per_document)
                if len(chosen) < len(all_chunks): limitations.append('Only selected chunks were read from ' + doc['id'])
                for chunk in chosen:
                    if len(calls) >= call_budget - 1:
                        budget_exhausted = True
                        break
                    try:
                        result = infer('extract', [chunk])
                        extractions.append({'chunk_id': chunk['id'], 'decision': result})
                        for item in result['evidence']:
                            ids = [chunk['original_ids'][i] for i in item['sentence_ids']]
                            card = {**item, 'doc_id': doc['id'], 'sentence_ids': ids,
                                    'quotes': [{'sentence_id': i, 'text': doc['sentences'][i],
                                                'locator': (doc.get('locators') or [{'sentence_id': j} for j in range(len(doc['sentences']))])[i]} for i in ids],
                                    'study_group': doc.get('study_group'), 'synthetic_demo': doc['synthetic_demo']}
                            card['evidence_id'] = 'ev_' + digest(card)[:28]
                            evidence.append(card)
                    except Exception as exc:
                        errors.append({'stage': 'extract', 'doc_id': doc['id'], 'error': type(exc).__name__})
            if budget_exhausted:
                errors.append({'stage': 'budget', 'error': 'Model call budget exhausted before all selected chunks were processed'})
            if prior_evidence:
                evidence = list(prior_evidence) + evidence
            if evidence and len(calls) < call_budget:
                # Synthesis sees exact source quotations, not ungrounded extraction explanations.
                sources = [{'id': e['evidence_id'], 'title': e['title'], 'sentences': [q['text'] for q in e['quotes']],
                            'url': e['url'], 'text_source': e['text_source'], 'synthetic_demo': e['synthetic_demo'],
                            'content_sha256': e['content_sha256']} for e in evidence]
                try:
                    final = infer('synthesize', sources)
                    verdict, reason = final['verdict'], final['reason']
                    limitations.extend(final['limitations'])
                    # Retain all extracted evidence, including contradictions omitted by synthesis.
                    stances = {e['stance'] for e in evidence} | {e['stance'] for e in final['evidence']}
                    if {'SUPPORTS', 'CONTRADICTS'} <= stances:
                        verdict = 'INCONCLUSIVE'
                        limitations.append('Supporting and contradicting evidence coexist; review scope and operating conditions.')
                except Exception as exc:
                    errors.append({'stage': 'synthesize', 'error': type(exc).__name__})
            if errors:
                status, verdict = 'partial_error', 'INCONCLUSIVE'
                reason = 'One or more retrieval/model/validation steps failed; no conclusive verdict accepted.'
        if errors and status in ('no_evidence', 'dry_run'):
            status = 'partial_error'
        for e in evidence: self.store.put('evidence', e['evidence_id'], e)
        def total(key):
            vals = [c.get('usage', {}).get(key) for c in calls]
            return sum(vals) if all(v is not None for v in vals) else None
        report = {
            'schema_version': '2', 'run_id': run_id, 'created_at': datetime.now(timezone.utc).isoformat(),
            'status': status, 'claim': claim['claim'], 'conditions': claim['conditions'], 'input': claim,
            'verdict': verdict, 'reason': reason, 'evidence': evidence, 'limitations': list(dict.fromkeys(limitations)),
            'validation_errors': [e['error'] for e in errors], 'errors': errors,
            'demo_only': any(d['synthetic_demo'] for d in selected),
            'scope': 'Evidence-based assessment of selected literature; not a universal scientific truth label.',
            'checks': 'Exact citation text and indices validated in code; semantic judgements remain model-produced.',
            'retrieved_documents': selected, 'queries': queries, 'search_trace': search_trace,
            'fulltext_trace': fulltext_trace, 'extractions': extractions, 'synthesis': final, 'model_calls': calls,
            'source_independence': {'distinct_publications': len({e['doc_id'] for e in evidence}),
                                    'curated_study_groups': sorted({str(e['study_group']) for e in evidence if e.get('study_group')}),
                                    'independence_verified': False},
            'simulation_handoff': {**adapt_simulation(claim, {}, run_id='lit_' + run_id),
                'asset': claim['asset'], 'fault': claim['fault'], 'sensor': claim['sensor'],
                'claim_conditions': claim['conditions'],
                'evidence_conditions': [{'evidence_id': e['evidence_id'], 'conditions': e['conditions']} for e in evidence],
                'ready_to_simulate': False},
            'provenance': {'prompt_version': 'literature-pipeline-v2', 'settings': cfg.public(),
                           'model_identity': self.model.identity if self.model else None, 'corpus_sha256': digest(docs)},
            'metrics': {'retrieval_seconds': retrieval_seconds, 'total_seconds': time.perf_counter()-start,
                        'model_calls': len(calls), 'model_cache_hits': sum(c.get('cached', False) for c in calls),
                        'input_tokens': total('input_tokens'), 'output_tokens': total('output_tokens'), 'cost_usd': total('cost_usd')},
        }
        return report

    def batch(self, claims, *, dry_run=False):
        if type(dry_run) is not bool: raise ValueError('dry_run must be boolean')
        if not isinstance(claims, list) or not 1 <= len(claims) <= self.settings.max_batch:
            raise ValueError('claims must be a nonempty list within max_batch')
        # Validate the entire batch before starting any potentially billable model calls.
        normalized = [normalize_claim(c) for c in claims]
        return ordered_batch(normalized, lambda c: self.verify(c, dry_run=dry_run),
                             self.settings.batch_workers, self.store)

    def prepare_batch(self, relations, *, dry_run=False, simulation_config=None):
        """Prepare independent relations in input order, with server-owned limits."""
        from .requirements import normalize_relation
        from .simulator import check_selection
        if type(dry_run) is not bool: raise ValueError('dry_run must be boolean')
        if not isinstance(relations, list) or not 1 <= len(relations) <= self.settings.max_batch:
            raise ValueError('relations must be a nonempty list within max_batch')
        # Validate every relation and shared execution selection before any work.
        normalized = [normalize_relation(r) for r in relations]
        jobs = [(r, check_selection(r, simulation_config)) for r in normalized]
        if len(jobs) > 1 and any('run_id' in config for _, config in jobs):
            raise ValueError('A shared run_id cannot be used for multiple simulator requests')
        return ordered_batch(jobs, lambda job: self.prepare_simulation(
            job[0], dry_run=dry_run, simulation_config=job[1]),
            self.settings.batch_workers, self.store)
