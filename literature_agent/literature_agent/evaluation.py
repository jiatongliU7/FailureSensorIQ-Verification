"""Held-out evaluation: gold never enters agent input or retrieval queries."""
from collections import Counter
from .agent import normalize_claim
from .core import VERDICTS


def evaluate(agent, cases, *, dry_run=False):
    if not isinstance(cases, list) or not cases: raise ValueError('Evaluation cases must be nonempty')
    normalized = []
    for case in cases:
        if not isinstance(case, dict) or case.get('gold') not in VERDICTS:
            raise ValueError('Every case requires gold: SUPPORTED/REFUTED/INCONCLUSIVE')
        claim = normalize_claim(case.get('input', case))
        if 'gold_documents' in case and (not isinstance(case['gold_documents'], list) or any(not isinstance(d, str) for d in case['gold_documents'])):
            raise ValueError('gold_documents must be a list of document IDs')
        if 'gold_evidence' in case:
            if not isinstance(case['gold_evidence'], list) or any(not isinstance(e, dict) or not isinstance(e.get('doc_id'), str) or not isinstance(e.get('sentence_ids'), list) or any(type(i) is not int or i < 0 for i in e['sentence_ids']) for e in case['gold_evidence']):
                raise ValueError('Invalid gold_evidence annotations')
        normalized.append(claim)
    reports = [agent.verify(claim, dry_run=dry_run) for claim in normalized]
    successful = {'completed', 'no_evidence'}
    eligible = all(r['status'] in successful for r in reports)
    confusion = {gold: {pred: 0 for pred in VERDICTS + ['ERROR']} for gold in VERDICTS}
    correct = 0
    tp = fp = fn = retrieval_found = retrieval_total = 0
    evidence_annotated = retrieval_annotated = 0
    for case, report in zip(cases, reports):
        pred = report['verdict'] if report['status'] in successful else 'ERROR'
        confusion[case['gold']][pred] += 1
        correct += pred == case['gold']
        if 'gold_documents' in case:
            retrieval_annotated += 1
            wanted = set(case['gold_documents'])
            found = {d['id'] for d in report['retrieved_documents']}
            # Deduplication retains aliases from every source.
            found.update(s['id'] for d in report['retrieved_documents'] for s in d.get('source_records', []))
            retrieval_found += len(wanted & found)
            retrieval_total += len(wanted)
        if 'gold_evidence' in case:
            evidence_annotated += 1
            wanted = {(e['doc_id'], i) for e in case['gold_evidence'] for i in e['sentence_ids']}
            found = {(e['doc_id'], i) for e in report['evidence'] for i in e['sentence_ids']}
            tp += len(wanted & found); fp += len(found - wanted); fn += len(wanted - found)
    f1 = []
    for label in VERDICTS:
        true = confusion[label][label]
        false_positive = sum(confusion[g][label] for g in VERDICTS if g != label)
        false_negative = sum(confusion[label][p] for p in VERDICTS + ['ERROR'] if p != label)
        den = 2*true + false_positive + false_negative
        f1.append(2*true/den if den else 0)
    # Retrieval-only runs cannot be reported as model classification benchmarks.
    dry = dry_run or agent.model is None
    return {'cases': len(cases), 'all_runs_completed': eligible, 'demo_only': any(r['demo_only'] for r in reports),
            'accuracy_including_errors': None if dry else correct/len(cases),
            'macro_f1_including_errors': None if dry else sum(f1)/len(f1),
            'macro_f1_labels': VERDICTS, 'confusion_matrix': confusion,
            'decisive_coverage': sum(r['status'] == 'completed' and r['verdict'] != 'INCONCLUSIVE' for r in reports)/len(cases),
            'status_counts': dict(Counter(r['status'] for r in reports)),
            'retrieval_recall': retrieval_found/retrieval_total if retrieval_total else None,
            'retrieval_annotated_cases': retrieval_annotated,
            'evidence_precision': tp/(tp+fp) if tp+fp and not dry else None,
            'evidence_recall': tp/(tp+fn) if tp+fn and not dry else None,
            'evidence_annotated_cases': evidence_annotated,
            'mean_seconds': sum(r['metrics']['total_seconds'] for r in reports)/len(reports),
            'run_ids': [r['run_id'] for r in reports],
            'notes': ['ERROR is a failed execution, not a scientific INCONCLUSIVE prediction.',
                      'Evidence metrics score extracted sentence references, not independent semantic truth.',
                      'Fix prompts/config on a development split; report once on held-out test claims.']}
