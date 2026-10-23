"""Evidence-driven bounded search policy. Free-form source text never becomes commands."""
import re


def query_key(query):
    return re.sub(r'\s+', ' ', query).strip().casefold()


def followup_queries(claim, previous, used, limit):
    stances = {e['stance'] for e in previous['evidence']}
    if {'SUPPORTS', 'CONTRADICTS'} <= stances:
        gap = 'conflicting_evidence'
    elif not previous['evidence']:
        gap = 'missing_evidence'
    else:
        gap = 'insufficient_scope_or_conditions'
    base = ' '.join(claim[k] for k in ('asset', 'fault', 'sensor')).strip() or claim['claim']
    # Balanced scope expansion rather than searching only for confirmation.
    suffixes = {
        'conflicting_evidence': ['operating conditions experimental comparison', 'limitations sensitivity specificity'],
        'missing_evidence': ['experimental measurement', 'fault diagnosis sensor study'],
        'insufficient_scope_or_conditions': ['operating conditions experimental validation', 'limitations counterexamples'],
    }[gap]
    candidates = [base + ' ' + suffix for suffix in suffixes]
    if claim['conditions']:
        candidates.insert(0, base + ' ' + claim['conditions'] + ' experimental study')
    if claim['asset'] and claim['fault']:
        candidates.append(claim['asset'] + ' ' + claim['fault'] + ' measurement')
    seen = {query_key(q) for q in used}
    queries = []
    for q in candidates:
        key = query_key(q)
        if key not in seen:
            queries.append(q)
            seen.add(key)
        if len(queries) >= limit: break
    return {'gap': gap, 'queries': queries[:limit], 'policy': 'deterministic-gap-policy-v1'}
