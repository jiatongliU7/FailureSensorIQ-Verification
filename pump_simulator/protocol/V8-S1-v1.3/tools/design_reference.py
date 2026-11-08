"""V8-S1-v1.3 frozen design reference: output-class failure isolation.

Standard library only. No physical solver or automatic recovery/re-screening.
"""
import math

K = 3
SORT_DECIMALS = 12


def pb44():
    """Normalized Paley Hadamard matrix of order 44, first 40 factor columns."""
    q = 43
    residues = {x*x % q for x in range(1, q)}
    def chi(x):
        x %= q
        return 0 if x == 0 else (1 if x in residues else -1)
    h = [[1] * 44] + [[1] + [chi(j-i) - int(i == j) for j in range(q)] for i in range(q)]
    return [row[1:41] for row in h]


def two_level_oa(size):
    """Sylvester/Walsh OA with basis-first columns. Strength 2, >= resolution III."""
    if size not in (16, 32):
        raise ValueError('Only the registered L16/L32 arrays are allowed')
    d = size.bit_length() - 1
    basis = [1 << i for i in range(d)]
    masks = basis + [mask for mask in range(1, size) if mask not in basis]
    rows = [[-1 if bin(row & mask).count('1') % 2 else 1 for mask in masks] for row in range(size)]
    return dict(size=size, column_masks=masks, rows=rows)


def screening_scenarios(parameters):
    if len(parameters) != 40:
        raise ValueError('Expected the frozen 40 parameters')
    result = []
    for i, signs in enumerate(pb44()):
        result.append(dict(id=f'PB{i+1:02d}', role='screening_PB', signs=signs,
                           values={p['id']:p['levels'][0 if s < 0 else 2] for p,s in zip(parameters,signs)}))
    result.append(dict(id='NOM', role='nominal_reference_not_in_effect_means', signs=None,
                       values={p['id']:p['nominal'] for p in parameters}))
    return result


def select_top_three(parameters, scenarios, ratios, required_relations):
    if not required_relations:
        return dict(status='NO_SCREENABLE_PATH', selected=[], ranking=[])
    if len(parameters) != 40 or len(scenarios) != 45:
        raise ValueError('Expected 40 parameters and PB44 plus nominal')
    bad = []
    for relation in required_relations:
        values = ratios.get(relation, [])
        if len(values) != 45:
            bad.append([relation, 'requires_44_plus_nominal'])
            continue
        for i,v in enumerate(values):
            if v is None or not isinstance(v,(float,int)) or not math.isfinite(v) or v < 0:
                bad.append([relation, scenarios[i]['id'], 'invalid_pair_ratio'])
    if bad:
        return dict(status='SCREENING_NOT_READY', selected=[], ranking=[], failures=bad)
    ranking=[]
    for p,parameter in enumerate(parameters):
        by_relation={}
        for relation in required_relations:
            means={}
            for sign in (-1,1):
                ids=[i for i,s in enumerate(scenarios[:44]) if s['signs'][p]==sign]
                means[str(sign)]=dict(n=len(ids),mean_r=math.fsum(ratios[relation][i] for i in ids)/len(ids))
            by_relation[relation]=dict(level_means=means,D=abs(means['1']['mean_r']-means['-1']['mean_r']))
        score=max(x['D'] for x in by_relation.values())
        ranking.append(dict(parameter_id=parameter['id'],registry_order=p,score=score,
                            sort_score=round(score,SORT_DECIMALS),per_relation=by_relation))
    ranking.sort(key=lambda x:(-x['sort_score'],x['registry_order']))
    for i,r in enumerate(ranking):r.update(rank=i+1,selected=i<K)
    return dict(status='RANKED',selected=[r['parameter_id'] for r in ranking[:K]],ranking=ranking,
                all_zero=all(r['score']==0 for r in ranking),third_fourth_sort_tie=ranking[2]['sort_score']==ranking[3]['sort_score'])


def lock_union(parameters, results, required_classes):
    """Isolate failed classes; only complete top-three rankings enter the union.

    Missing results are failures, never silently successes. The mapping is
    locked after screening; a repaired class needs a NEW protocol version.
    """
    healthy=[];isolated={}
    known={p['id'] for p in parameters}
    for c in required_classes:
        result=results.get(c,{})
        selected=result.get('selected',[])
        valid=(result.get('status')=='RANKED' and isinstance(selected,(list,tuple)) and len(selected)==3
               and len(set(selected))==3 and all(pid in known for pid in selected))
        if valid:
            healthy.append(c)
        else:
            isolated[c]=dict(status='SCREENING_NOT_READY',r_lo=None,r_hi=None,
              interval_status='INCONCLUSIVE',physical_result='INCONCLUSIVE',
              scientific_verdict='INCONCLUSIVE',selected_parameter_ids=None,
              reasons=result.get('failures') or [result.get('status','missing_class_result'),
                       'complete_valid_top3_not_available'],repair_requires_new_version=True)
    chosen={pid for c in healthy for pid in results[c]['selected']}
    ids=[p['id'] for p in parameters if p['id'] in chosen]
    m=len(ids)
    meta=dict(included_classes=healthy,isolated_classes=isolated,
              selection_lock_required=True,repair_requires_new_version=True)
    if m>31:return dict(status='STOP_M_GT_31',parameter_ids=ids,m=m,no_truncation=True,**meta)
    if m==0:return dict(status='NO_RANKED_CLASSES',parameter_ids=[],m=0,design_size=None,**meta)
    return dict(status='READY',parameter_ids=ids,m=m,design_size=16 if m<=15 else 32,**meta)


def eligible_interval(profile_id,selection_lock,ratios,size):
    """Later valid raw data cannot rehabilitate a failed class in this version."""
    isolated=selection_lock.get('isolated_classes',{})
    if profile_id in isolated:return dict(isolated[profile_id])
    if profile_id not in selection_lock.get('included_classes',[]):
        return dict(status='NOT_REGISTERED',r_lo=None,r_hi=None,
                    physical_result='INCONCLUSIVE',scientific_verdict='INCONCLUSIVE')
    return complete_interval(ratios,size)


def shared_interval(parameters, union_ids):
    lookup={p['id']:p for p in parameters}
    ids=[p['id'] for p in parameters if p['id'] in set(union_ids)]
    if len(ids)!=len(union_ids) or len(set(ids))!=len(ids):raise ValueError('Invalid union IDs')
    if not 3<=len(ids)<=31:raise ValueError('STOP: m must be 3..31, never truncate')
    size=16 if len(ids)<=15 else 32
    design=two_level_oa(size)
    nominal={p['id']:p['nominal'] for p in parameters}
    rows=[];canonical={}
    for i,signs in enumerate(design['rows']):
        values=dict(nominal)
        for pid,sign in zip(ids,signs):values[pid]=lookup[pid]['levels'][0 if sign<0 else 2]
        key=tuple(values[p['id']] for p in parameters)
        rowid=f'OA{i+1:02d}'
        canonical.setdefault(key,rowid)
        rows.append(dict(id=rowid,signs=signs[:len(ids)],values=values,canonical_case_id=canonical[key]))
    rows.append(dict(id='NOM',signs=None,values=nominal,canonical_case_id='NOM'))
    return dict(m=len(ids),parameter_ids=ids,size=size,rows=rows,
                unique_configurations=len({tuple(r['values'][p['id']] for p in parameters) for r in rows}),
                scope='selected union parameters at this fixed orthogonal array only, may understate uncertainty')


def complete_interval(ratios,size):
    if len(ratios)!=size+1 or any(v is None or not math.isfinite(v) or v<0 for v in ratios):
        return dict(status='INTERVAL_INCOMPLETE',r_lo=None,r_hi=None)
    return dict(status='COMPLETE',r_lo=min(ratios),r_hi=max(ratios))


def case_category(lo,hi):
    if (lo is None or hi is None or not math.isfinite(lo) or not math.isfinite(hi)
        or lo < 0 or hi < lo):return 'INVALID'
    if lo>1:return 'DETECTABLE'
    if hi<1:return 'NOT_DETECTABLE'
    return 'INCONCLUSIVE'


def absolute_contrast_bounds(low_mean_bounds,high_mean_bounds):
    """Numerical uncertainty of |mu_high-mu_low|, not parameter uncertainty."""
    a=high_mean_bounds[0]-low_mean_bounds[1]
    b=high_mean_bounds[1]-low_mean_bounds[0]
    return (0 if a<=0<=b else min(abs(a),abs(b)),max(abs(a),abs(b)))


def environment_veto(base_cell, cases25, nominal_env, required_ops):
    """Per matched OP; a nominal environmental check can only downgrade.

    nominal_env[(op,temp)] includes a nominal r and *numerical* r_bounds.
    The latter are not parameter-sensitivity intervals.
    """
    opposites=[];unresolved=[]
    for op in required_ops:
        base=cases25[op]
        basecat=case_category(base['r_lo'],base['r_hi'])
        for temp in (15,35):
            e=nominal_env.get((op,temp))
            if not e or not e.get('valid') or not e.get('numeric_stable'):
                unresolved.append([op,temp,'missing_or_numerically_unresolved']);continue
            cat=case_category(*e['numerical_r_bounds'])
            if cat not in ('DETECTABLE','NOT_DETECTABLE'):
                unresolved.append([op,temp,'nominal_touches_threshold']);continue
            if {basecat,cat}=={'DETECTABLE','NOT_DETECTABLE'}:
                opposites.append([op,temp,basecat,cat])
    final=base_cell
    reason='NO_UPGRADE; nominal-only environment check'
    if base_cell in ('DETECTABLE','NOT_DETECTABLE'):
        if opposites:final='INCONCLUSIVE';reason='环境依赖'
        elif unresolved:final='INCONCLUSIVE';reason='环境扫描缺失或数值不确定'
    return dict(base_25C_physical_result=base_cell,final_physical_result=final,
                environment_dependent=bool(opposites),reason=reason,opposites=opposites,unresolved=unresolved)
