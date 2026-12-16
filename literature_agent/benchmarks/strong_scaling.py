"""Fixed 80-relation strong scaling; offline local and scripted I/O workloads.

No external model, literature service, GPU or MATLAB is used. The scripted model
copies artificial source values to exercise the real parameter-validation path;
its delay models waiting only and is not measured model-inference performance.
"""
import argparse
from copy import deepcopy
import csv
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import platform
import statistics
import sys
import tempfile
from threading import Lock
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from literature_agent.agent import LiteratureAgent
from literature_agent.config import Settings
from literature_agent.documents import document
from literature_agent.models import Completion
from literature_agent.requirements import RequirementRegistry


SELECTION = dict(severity=3, variant='primary', op=5, ambient_C=25, scenario_id='NOM')


def semantic_signature(report):
    """Compare research outputs, prompts and budgets; omit execution-only fields."""
    handoff = deepcopy(report['simulation_handoff'])
    for key in ('simulator_input', 'request_template'):
        if handoff.get(key): handoff[key].pop('run_id', None)
    value = {key: report.get(key) for key in (
        'schema_version', 'input', 'status', 'stop_reason', 'verdict', 'reason',
        'requirements', 'retrieval_targets', 'parameter_candidates',
        'retrieved_documents', 'queries', 'limitations', 'errors', 'demo_only')}
    value['simulation_handoff'] = handoff
    # The budget and per-run round order must match; cache hit/timing traces may differ.
    value['rounds'] = [{k: v for k, v in r.items() if k != 'search_trace'} for r in report['rounds']]
    value['model_calls'] = [{k: c.get(k) for k in (
        'stage', 'doc_id', 'messages', 'raw_model_output', 'prompt_sha256', 'error')}
        for c in report['model_calls']]
    value['budget_used'] = {k: report['metrics'][k] for k in ('queries', 'model_calls', 'search_rounds')}
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


class Activity:
    def __init__(self):
        self.lock = Lock()
        self.active = self.peak = self.calls = 0

    def __enter__(self):
        with self.lock:
            self.active += 1
            self.calls += 1
            self.peak = max(self.peak, self.active)

    def __exit__(self, *args):
        with self.lock: self.active -= 1


def fixture_values(rules):
    values = {}
    sentences = []
    for name, spec in rules['fields'].items():
        if spec['type'] == 'string':
            value = 'fixture_' + name
            sentence = f'{name}: {value}.'
        elif spec['type'] == 'table':
            value = [[1, 20], [2, 15]]
            sentence = f'{name}: points (1, 20) and (2, 15), units {spec["unit"]}.'
        else:
            low = spec.get('minimum', spec.get('exclusive_minimum', 0))
            value = (low + spec['maximum']) / 2 if 'maximum' in spec else low + 1
            sentence = f'{name} was {value} {spec["unit"]}.'
        values[name] = dict(value=value, unit=spec['unit'], sentence=sentence)
        sentences.append(sentence)
    return values, document('scripted-physical-fixture', 'Synthetic pump parameter fixture',
                            sentences, synthetic_demo=True)


class ScriptedProvider:
    name = 'scripted-io-fixture'

    def __init__(self, source, delay):
        self.source, self.delay, self.activity = source, delay, Activity()

    def search(self, query, limit):
        with self.activity:
            time.sleep(self.delay)
            return [deepcopy(self.source)]


class ScriptedModel:
    model = identity = 'scripted-extraction-no-real-inference-v1'

    def __init__(self, values, delay):
        self.values, self.delay, self.activity = values, delay, Activity()

    def generate(self, messages, schema):
        with self.activity:
            time.sleep(self.delay)
            payload = json.loads(messages[1]['content'])
            doc = payload['documents'][0]
            sentences = {s['text']: s['sentence_id'] for s in doc['sentences']}
            parameters = []
            for field in payload['required_inputs']:
                value = self.values[field['id']]
                if value['sentence'] not in sentences: continue
                parameters.append(dict(field_id=field['id'], value=value['value'], unit=value['unit'],
                    doc_id=doc['doc_id'], sentence_ids=[sentences[value['sentence']]],
                    scenario='scripted synthetic fixture', conditions='benchmark only', applicability='matching'))
            return Completion(json.dumps({'parameters': parameters, 'limitations': []}),
                              {'input_tokens': 0, 'output_tokens': 0, 'cost_usd': 0})


def run_trial(workload, workers, trial, model_delay, search_delay):
    rules = RequirementRegistry().rules
    grid = [dict(asset='pump', fault=fault, sensor=sensor, question_id=f'case_{i:02d}')
            for i, (fault, sensor) in enumerate(itertools.product(rules['faults'], rules['sensors']))]
    with tempfile.TemporaryDirectory() as folder:
        kwargs = {}
        cfg = Settings(data_dir=folder, batch_workers=workers,
                       max_search_concurrency=8, max_model_concurrency=8, model_cache=False)
        model = provider = None
        if workload == 'scripted_io':
            values, source = fixture_values(rules)
            model, provider = ScriptedModel(values, model_delay), ScriptedProvider(source, search_delay)
            kwargs.update(model=model, providers=[provider])
        else:
            cfg.corpus_paths = [str(ROOT / 'examples/demo_corpus.jsonl')]
        setup_start = time.perf_counter()
        agent = LiteratureAgent(cfg, **kwargs)
        setup_s = time.perf_counter() - setup_start
        original = agent.prepare_simulation
        completions = {}
        completion_lock = Lock()

        def measured(*args, **kwargs):
            job_start = time.perf_counter()
            report = original(*args, **kwargs)
            finished = time.perf_counter()
            with completion_lock:
                completions[report['input']['question_id']] = (finished - start, finished - job_start)
            return report

        agent.prepare_simulation = measured
        start_cpu = time.process_time()
        start = time.perf_counter()
        reports = agent.prepare_batch(grid, dry_run=workload == 'local_dry_run', simulation_config=SELECTION)
        wall_s = time.perf_counter() - start
        cpu_s = time.process_time() - start_cpu
        assert [r['input']['question_id'] for r in reports] == [r['question_id'] for r in grid]
        assert all(not r['errors'] and r['simulation_handoff']['request_valid'] for r in reports)
        assert all(not r['simulation_handoff']['ready_to_simulate'] for r in reports)
        if workload == 'scripted_io':
            assert all(r['simulation_handoff']['evidence_complete'] for r in reports)
            assert model.activity.calls == 80  # no inference/result-cache savings in scaling headline
            assert model.activity.peak <= cfg.max_model_concurrency
            assert provider.activity.peak <= cfg.max_search_concurrency
        items = [dict(question_id=r['input']['question_id'], semantic_sha256=semantic_signature(r),
                      service_ms=completions[r['input']['question_id']][1] * 1000,
                      completion_ms=completions[r['input']['question_id']][0] * 1000,
                      model_calls=r['metrics']['model_calls'], queries=r['metrics']['queries'])
                 for r in reports]
        p95 = lambda values: sorted(values)[math.ceil(.95 * len(values)) - 1]
        return dict(workload=workload, trial=trial, workers=workers, n=len(reports),
            setup_s=setup_s, wall_s=wall_s, cpu_s=cpu_s, throughput=len(reports)/wall_s,
            p95_service_ms=p95([x['service_ms'] for x in items]),
            p95_completion_ms=p95([x['completion_ms'] for x in items]),
            model_calls=sum(x['model_calls'] for x in items),
            search_cache_hits=sum(r['metrics']['search_cache_hits'] for r in reports),
            physical_model_calls=model.activity.calls if model else 0,
            physical_search_calls=provider.activity.calls if provider else 0,
            peak_model_calls=model.activity.peak if model else 0,
            peak_search_calls=provider.activity.peak if provider else 0, cases=items)


def summarize(runs):
    summaries = []
    for workload in sorted({r['workload'] for r in runs}):
        values = [r for r in runs if r['workload'] == workload]
        baseline = statistics.median(r['wall_s'] for r in values if r['workers'] == 1)
        for workers in sorted({r['workers'] for r in values}):
            group = [r for r in values if r['workers'] == workers]
            row = dict(workload=workload, workers=workers, trials=len(group))
            for key in ('wall_s', 'setup_s', 'cpu_s', 'throughput', 'p95_service_ms', 'p95_completion_ms'):
                row[key] = statistics.median(r[key] for r in group)
            row.update(speedup=baseline/row['wall_s'], efficiency=baseline/row['wall_s']/workers)
            summaries.append(row)
    return summaries


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True, help='New output directory')
    parser.add_argument('--trials', type=int, default=3)
    parser.add_argument('--model-delay-ms', type=float, default=50)
    parser.add_argument('--search-delay-ms', type=float, default=10)
    parser.add_argument('--workload', choices=['both', 'local_dry_run', 'scripted_io'], default='both')
    args = parser.parse_args(argv)
    if not 1 <= args.trials <= 20: parser.error('trials must be 1–20')
    if any(not math.isfinite(x) or not 0 <= x <= 1000 for x in (args.model_delay_ms, args.search_delay_ms)):
        parser.error('delays must be finite, 0–1000 ms')
    args.out.mkdir(parents=True, exist_ok=False)
    record = dict(protocol='independent-relations-strong-scaling-v1', python=platform.python_version(),
                  platform=platform.platform(), architecture=platform.machine(), cpu_count=os.cpu_count(),
                  fixed_cases=80, workers=[1, 2, 4, 8], trials=args.trials,
                  model_delay_ms=args.model_delay_ms, search_delay_ms=args.search_delay_ms,
                  global_search_limit=8, global_model_limit=8, model_cache=False,
                  source_base='67389514fd43fbaac9e899db1da1cb7f5e969dc0',
                  source_sha256={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in sorted(list((ROOT / 'literature_agent').glob('*.py')) +
                                      list((ROOT / 'literature_agent/rules').glob('*.json')) + [Path(__file__).resolve()])},
                  notes=['Offline only: no external model/service/solver.',
                         'Each run uses a fresh agent/database; initialization is recorded separately.',
                         'Completion p95 includes batch queue/prevalidation; service p95 excludes batch queue.',
                         'Scripted waits demonstrate scheduling, not measured online inference speedup.',
                         'Local dry-run may slow down under GIL and SQLite contention.'], runs=[])
    expected = {}
    workloads = ['local_dry_run', 'scripted_io'] if args.workload == 'both' else [args.workload]
    for trial in range(args.trials):
        # Rotate worker order to reduce fixed-order/warm-machine bias.
        counts = [1, 2, 4, 8]
        counts = counts[trial % 4:] + counts[:trial % 4]
        for workload in workloads:
            for workers in counts:
                row = run_trial(workload, workers, trial, args.model_delay_ms/1000, args.search_delay_ms/1000)
                signatures = [x['semantic_sha256'] for x in row['cases']]
                if workload in expected and signatures != expected[workload]:
                    raise RuntimeError('Research outputs or per-case budgets changed across worker counts/trials')
                expected[workload] = signatures
                record['runs'].append(row)
                (args.out / 'runs.json').write_text(json.dumps(record, indent=2) + '\n')
                print(f'{workload} trial={trial} workers={workers}: {row["wall_s"]:.3f}s; outputs match', flush=True)
    rows = summarize(record['runs'])
    with (args.out / 'summary.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)
    body = '# Fixed 80-relation strong scaling\n\nOffline measurements; scripted I/O is synthetic waiting, not real model inference.\n\n'
    body += '| Workload | Workers | Median s | Cases/s | Speedup | Efficiency | p95 completion ms |\n|---|---:|---:|---:|---:|---:|---:|\n'
    for row in rows:
        body += f'| {row["workload"]} | {row["workers"]} | {row["wall_s"]:.4f} | {row["throughput"]:.2f} | {row["speedup"]:.2f}× | {row["efficiency"]:.1%} | {row["p95_completion_ms"]:.2f} |\n'
    body += '\nAll per-case semantic signatures match across workers and trials. Setup excluded above; see runs.json.\n'
    (args.out / 'SUMMARY.md').write_text(body)


if __name__ == '__main__': main()
