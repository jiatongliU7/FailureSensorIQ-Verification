"""Score only saved predictions. No inference or training in this module."""
import json,sys,collections
from pathlib import Path
import pandas as pd
import numpy as np
from experiment import prepare,OUT,BASE,read,write,context,now
from data import sha,OPS,FAULTS,SENSORS,scales
from evaluate import decision,records

def counts(data):
    out=[]
    for fault in FAULTS[1:]:
        for sensor in SENSORS:
            row=dict(claim_id='PA%03d'%((FAULTS.index(fault)-1)*10+SENSORS.index(sensor)+1),fault=fault,sensor=sensor,ambient_C=25)
            for level in [1,2,3]:
                cases=[r for r in data['rows'] if r['fault_type']==fault and r['ambient_C']==25 and r['severity']==level]
                assert len(cases)==(0 if fault=='bearing_damage' and level!=3 else 9)
                found=[];valid=0;edge=0
                for r in cases:
                    b=r[sensor]
                    assert b['claim_id']==row['claim_id']
                    measured=decision(b,{m['feature_key']:m.get('signed_delta') for m in b['measurements']})['category']
                    if measured!='UNAVAILABLE':
                        assert measured==b['verdict']
                        valid+=1
                        if measured=='DETECTABLE':found.append(r['op'])
                        if measured=='INCONCLUSIVE':edge+=1
                pref='L'+str(level)+'_'
                row[pref+'detectable']=len(found) if valid else None
                row[pref+'eligible']=valid
                row[pref+'borderline']=edge if valid else None
                row[pref+'ops']=' '.join(sorted(found))
                row[pref+'reason']='' if valid==9 else 'outer_only_L3' if not cases else 'separate_coast_experiment' if sensor=='coast_down_time' else 'unavailable_or_unmodeled' if not valid else 'incomplete_eligibility'
            out.append(row)
    result=pd.DataFrame(out)
    for k in result:
        if k.endswith(('_detectable','_borderline')):result[k]=result[k].astype('Int64')
    return result

def tables(p,d):
    # Vectorized equivalent of round-one macro, augmented with severity strata.
    p=p[p.primary&~p.healthy_identity]
    core=['split','model','context_id'];per=[];avg=[]
    for axes in [[],['sensor'],['fault'],['op'],['severity'],['fault','sensor'],['op','sensor'],['severity','sensor'],
                 ['fault','op','sensor'],['fault','severity','sensor'],['op','severity','sensor'],['fault','op','severity','sensor'],['sensor','feature_key']]:
        grouping='+'.join(axes) or 'all'
        group=core+['seed']+axes
        heads=list(dict.fromkeys(group+['sensor','feature_key']))
        feat=p.groupby(heads).normalized_squared_error.mean().pow(.5)
        scores=feat.groupby(level=list(dict.fromkeys(group+['sensor']))).mean().groupby(level=group).mean().rename('nrmse')
        g=p.groupby(group).agg(n_cases=('case_id','nunique'),n_features=('case_id','size'),n_valid_errors=('normalized_squared_error','count')).join(scores)
        if 'feature_key' not in axes:g=g.join(d.groupby(group).agg(decision_accuracy=('correct','mean'),decision_n=('correct','size')))
        else:g['decision_accuracy']=np.nan;g['decision_n']=0
        g=g.reset_index()
        g['grouping']=grouping
        per.append(g)
        a=g.groupby(core+axes).agg(seed_count=('seed','size'),nrmse_mean=('nrmse','mean'),nrmse_std=('nrmse','std'),
            decision_accuracy_mean=('decision_accuracy','mean'),decision_accuracy_std=('decision_accuracy','std'),
            n_cases_per_seed=('n_cases','first'),n_valid_errors_per_seed=('n_valid_errors','first'),decision_n_per_seed=('decision_n','first')).reset_index()
        for metric in ('nrmse','decision_accuracy'):
            a.loc[(a.seed_count==1)&a[metric+'_mean'].notna(),metric+'_std']=0.
        a['grouping']=grouping
        avg.append(a)
    return pd.concat(per,ignore_index=True),pd.concat(avg,ignore_index=True)

def main():
    cfg,data,folds,schema=prepare()
    reg=read(OUT/'REGISTRATION.json')
    lock=read(OUT/'EVALUATION_LOCK.json')
    assert sha(OUT/'SELECTION_LOCK.json')==lock['selection_lock_sha256']
    assert all(sha(p)==v for p,v in reg['source_hashes'].items())
    pred=[];dec=[]
    for f in folds:
        ids=f['train']+f['val']
        for name in cfg['methods']:
            for seed in ([0] if name=='interpolation' else cfg['seeds']):
                fn=f"{f['name']}_{name}_{seed}.npz"
                path=OUT/'heldout'/fn
                assert sha(path)==lock['heldout_hashes'][fn]
                with np.load(path) as saved:
                    np.testing.assert_equal(saved['test_ids'],f['test'])
                    np.testing.assert_equal(saved['scale'],scales(data,ids))
                    v,d=records(data,f,name,seed,saved['prediction'],ids)
                for row in v+d:
                    row['context_id']=context(name)
                    if row['fault']=='mounting_fault' and row['severity']!=3:
                        row['scope_flag']='v110_nominal_support_L1_L2_no_separate_modal_measurement'
                pred.extend(v);dec.extend(d)
    p=pd.DataFrame(pred);d=pd.DataFrame(dec)
    assert d.eligible_prediction.all() and not d.duplicated(['split','model','seed','case_id','sensor']).any()
    assert not p.duplicated(['split','model','seed','case_id','sensor','feature_key']).any()
    assert p.loc[p.healthy_identity,'prediction'].eq(0).all()
    seed,avg=tables(p,d)
    scores=avg[avg.grouping.eq('all')].copy()
    assert len(scores)==10 and all(scores.decision_n_per_seed==scores.split.map({'B':423,'A':2178}))
    conf=d.groupby(['split','model','seed','context_id','truth_category','predicted_category']).size().reset_index(name='n')
    lat=pd.read_csv(OUT/'latency.csv')
    summary=lat.groupby(['split','model','seed']).mean_us.mean().groupby(level=['split','model']).agg(['mean','std']).fillna(0).reset_index().rename(columns={'mean':'mean_us','std':'seed_std_us'})
    scores=scores.merge(summary,on=['split','model'])
    timing=[];omissions=[]
    for r in data['rows']:
        t=data['timings'][r['case_id']]
        timing.append(dict(case_id=r['case_id'],fault=r['fault_type'],op=r['op'],severity=r['severity'],ambient_C=r['ambient_C'],
            context_id='historical_simulation',**{k:t.get(k) for k in ['wall_s','initialization_s','integration_s','balance_s','postprocess_s','storage_s','unattributed_overhead_s']}))
        if r['fault_type']=='healthy':continue
        for s in SENSORS:
            if not any(m.get('signed_delta') is not None for m in r[s]['measurements']):
                omissions.append(dict(case_id=r['case_id'],fault=r['fault_type'],sensor=s,reason=r[s]['reason'],coverage=r[s]['coverage']))
    for name,df in [('predictions',p),('decisions',d),('metrics_per_seed',seed),('metrics',avg),('confusion',conf),
        ('comparison',scores),('detection_counts_25C',counts(data)),('simulation_timings',pd.DataFrame(timing)),('omitted_outputs',pd.DataFrame(omissions))]:
        df.to_csv(OUT/(name+'.csv'),index=False)
    b=scores[scores.split=='B']
    chosen=min(b.to_dict('records'),key=lambda r:(r['nrmse_mean'],-r['decision_accuracy_mean'],cfg['methods'].index(r['model'])))
    write(OUT/'DEPLOYMENT_SELECTION.json',dict(selected=chosen['model'],criterion=cfg['deployment_selection'],assessment='descriptive, not an independent test of the deployed selection',utc=now()))
    print(scores[['split','model','nrmse_mean','nrmse_std','decision_accuracy_mean','decision_accuracy_std','mean_us','seed_std_us']].to_string(index=False))

if __name__=='__main__':main()
