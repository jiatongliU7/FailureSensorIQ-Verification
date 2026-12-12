"""Metrics and archived-assay-conditioned decisions. Never updates the 80-cell verdicts."""
import time
import numpy as np
import pandas as pd

from data import SENSORS, finite, scales


def decision(block, values):
    """Reapply original interval comparisons, using the archived instrument/error metadata.

    This is conditional on a completed simulation's measurement specification, not
    a deployable uncertainty estimate for the surrogate. Predicted thresholds are
    deliberately not invented from unavailable cross-axis/density outputs.
    """
    names = ['feature','harmonic2','harmonic3'] if block['claim_id']=='PA010' else ['feature']
    parts = {m['component']:m for m in block['measurements']}
    ratios, lows, highs = [], [], []
    for name in names:
        m = parts.get(name,{})
        value = values.get(m.get('feature_key'))
        t, tb, e = m.get('threshold_main'), m.get('threshold_numerical_bounds'), m.get('delta_numerical_error')
        if not (m.get('component_eligible') is True and m.get('component_numerical_state')=='PASS'
                and finite(value) and finite(t) and t>0 and finite(e) and e>=0
                and isinstance(tb,list) and len(tb)==2 and all(finite(v) and v>0 for v in tb)):
            return dict(category='UNAVAILABLE', r=None, lower=None, upper=None)
        ratios.append(abs(value)/t)
        lows.append(max(0,abs(value)-e)/tb[1])
        highs.append((abs(value)+e)/tb[0])
    r,lo,hi = min(ratios),min(lows),min(highs)
    return dict(category='DETECTABLE' if lo>1 else 'NOT_DETECTABLE' if hi<1 else 'INCONCLUSIVE',
                r=r,lower=lo,upper=hi,near_threshold=any(.5<=v<=2 for v in ratios))


def replay(data):
    checked = 0
    categories = {}
    for r in data['rows']:
        if r['fault_type']=='healthy':
            continue
        for sensor in SENSORS:
            b=r[sensor]
            values={m['feature_key']:m.get('signed_delta') for m in b['measurements']}
            out=decision(b,values)
            if out['category']=='UNAVAILABLE':
                continue
            assert out['category']==b['verdict'], (r['case_id'],sensor,out,b['verdict'])
            if finite(b.get('r')):
                assert np.isclose(out['r'],b['r'],rtol=1e-12,atol=1e-14)
            checked+=1
            categories[out['category']]=categories.get(out['category'],0)+1
    return dict(exact_replayed_decisions=checked,class_counts=categories,
                scope='Archived-threshold and numerical-error conditioned; no surrogate uncertainty claim')


def records(data, fold, model, seed, pred, training_ids):
    scale = scales(data,training_ids)
    values, decisions = [], []
    context='local_mlp' if model=='mlp' else 'local_interpolation'
    for k,i in enumerate(fold['test']):
        r=data['rows'][i]
        common=dict(split=fold['split'],fold=fold['name'],model=model,seed=seed,
                    case_id=r['case_id'],fault=r['fault_type'],severity=r['severity'],op=r['op'],
                    ambient_C=r['ambient_C'],context_id=context)
        for j,key in enumerate(data['keys']):
            if not np.isfinite(data['y'][i,j]):
                continue
            error=pred[k,j]-data['y'][i,j] if np.isfinite(pred[k,j]) else None
            values.append(dict(common,sensor=key[0],feature_key=key[1],unit=key[2],
                primary=key in data['primary'],truth=data['y'][i,j],prediction=pred[k,j],
                signed_error=error,training_RMS_scale=scale[j],
                normalized_squared_error=(error/scale[j])**2 if error is not None and np.isfinite(scale[j]) else None,
                healthy_identity=r['fault_type']=='healthy',
                scope_flag='outer_L3_only' if r['fault_type']=='bearing_damage' else 'v1.10_support_outside_20pct_guard' if r['fault_type']=='mounting_fault' else 'in_registered_grid'))
        if r['fault_type']=='healthy':
            continue
        for sensor in SENSORS:
            b=r[sensor]
            truth=decision(b,{m['feature_key']:m.get('signed_delta') for m in b['measurements']})
            if truth['category']=='UNAVAILABLE':
                continue
            pvalues={key[1]:float(pred[k,j]) for j,key in enumerate(data['keys']) if key[0]==sensor}
            predicted=decision(b,pvalues)
            decisions.append(dict(common,sensor=sensor,claim_id=b['claim_id'],
                truth_category=truth['category'],predicted_category=predicted['category'],
                truth_r=truth['r'],predicted_r=predicted['r'],
                predicted_r_lower=predicted['lower'],predicted_r_upper=predicted['upper'],
                archived_near_threshold=truth['near_threshold'],
                correct=int(predicted['category']==truth['category']),
                eligible_prediction=predicted['category']!='UNAVAILABLE',
                protocol='archived_assay_conditioned; not end_to_end_detection'))
    return values,decisions


def metric_tables(predictions,decisions):
    p=pd.DataFrame(predictions)
    p=p[(~p.healthy_identity)&p.primary].copy()
    d=pd.DataFrame(decisions)
    per_seed=[]
    groupings=[[],['sensor'],['fault'],['op'],['fault','sensor'],['op','sensor'],
               ['fault','op','sensor'],['sensor','feature_key']]
    for axes in groupings:
        groups=['split','model','seed','context_id']+axes
        for key,g in p.groupby(groups,dropna=False):
            row=dict(zip(groups,key)); row.update(grouping='all' if not axes else '+'.join(axes))
            # Normalize within physical feature definition, then macro-average features within sensor,
            # then sensors. Do not pool RMS, 1x, 2x, and envelope values as one physical feature.
            feature=g.groupby(['sensor','feature_key']).normalized_squared_error.mean().pow(.5)
            nrmse=feature.groupby(level='sensor').mean().mean()
            row.update(nrmse=float(nrmse),n_features=int(len(g)),
                       n_valid_errors=int(g.normalized_squared_error.notna().sum()),
                       n_cases=int(g.case_id.nunique()))
            dg=d
            for col in ['split','model','seed']+[a for a in axes if a!='feature_key']:
                dg=dg[dg[col]==row[col]]
            # Physical-head rows cannot represent the three-component outer relation as a single head.
            row['decision_accuracy']=float(dg.correct.mean()) if len(dg) and 'feature_key' not in axes else None
            row['decision_n']=len(dg) if 'feature_key' not in axes else 0
            per_seed.append(row)
    ps=pd.DataFrame(per_seed)
    aggregation=[]
    for grouping,g in ps.groupby('grouping'):
        axes=[] if grouping=='all' else grouping.split('+')
        for key,gg in g.groupby(['split','model','context_id']+axes,dropna=False):
            row=dict(zip(['split','model','context_id']+axes,key));row['grouping']=grouping
            row['seed_count']=len(gg)
            for metric in ['nrmse','decision_accuracy']:
                vals=gg[metric].dropna()
                row[metric+'_mean']=float(vals.mean()) if len(vals) else None
                row[metric+'_std']=float(vals.std(ddof=1)) if len(vals)>1 else 0. if len(vals) else None
            row.update(n_cases_per_seed=int(gg.n_cases.iloc[0]),decision_n_per_seed=int(gg.decision_n.iloc[0]),
                       n_valid_errors_per_seed=int(gg.n_valid_errors.iloc[0]))
            aggregation.append(row)
    confusion=d.groupby(['split','model','seed','context_id','truth_category','predicted_category']).size().reset_index(name='n')
    return p, d, ps, pd.DataFrame(aggregation), confusion


def benchmark(predictor, point, config):
    for _ in range(config['warmup']):
        predictor.predict(point)
    times=[]
    for _ in range(config['repeats']):
        start=time.perf_counter_ns()
        predictor.predict(point)
        times.append((time.perf_counter_ns()-start)/1000.)
    return dict(mean_us=float(np.mean(times)),std_us=float(np.std(times,ddof=1)),
                median_us=float(np.median(times)),p95_us=float(np.quantile(times,.95)),
                warmup=config['warmup'],repeats=config['repeats'],batch_size=1)
