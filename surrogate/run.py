"""One registered round; refuses output overwrite. Never contacts the simulation VM."""
import argparse
import contextlib
import datetime as dt
import io
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

import numpy as np
import pandas as pd
import scipy
import torch

from data import load, splits, sha
from models import fit, Interpolator
from evaluate import replay, records, metric_tables, benchmark


def write(path,obj):
    def clean(x):
        if isinstance(x,dict):return {str(k):clean(v) for k,v in x.items()}
        if isinstance(x,(tuple,list)):return [clean(v) for v in x]
        if isinstance(x,(np.integer,)):return int(x)
        if isinstance(x,(float,np.floating)):return float(x) if np.isfinite(x) else None
        return x
    path.write_text(json.dumps(clean(obj),ensure_ascii=False,allow_nan=False,indent=2)+'\n')


def hardware():
    p=subprocess.run(['system_profiler','SPHardwareDataType','-json'],capture_output=True,text=True) if sys.platform=='darwin' else None
    out=dict(machine=platform.machine(),platform=platform.platform(),python=platform.python_version())
    if p:
        try:
            h=json.loads(p.stdout)['SPHardwareDataType'][0]
            out.update({k:h.get(k) for k in ['machine_name','machine_model','chip_type','physical_memory','number_processors']})
        except (ValueError,KeyError,IndexError):pass
    return out


def start_wandb(out,config):
    if os.environ.get('PUMP_LOG_WANDB') != '1':
        return None,dict(mode='local_CSV',reason='Optional remote logging disabled')
    # The official SDK handles existing authentication. No credential files, environment
    # values, settings dumps, or API-key properties are inspected by this application.
    os.environ['WANDB_CACHE_DIR']=str(out/'wandb_cache')
    os.environ['WANDB_DATA_DIR']=str(out/'wandb_data')
    os.environ['WANDB_DIR']=str(out)
    try:
        import wandb
        with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
            logged=wandb.login(prompt=False,verify=False)
        if not logged:
            return None,dict(mode='local_CSV',reason='No existing W&B login reported by SDK')
        run=wandb.init(project=config['wandb']['project'],name=out.name,dir=str(out),
            config=config,settings=wandb.Settings(init_timeout=30,x_disable_stats=True,disable_code=True,
                                                 console='off',silent=True))
        return run,dict(mode='online',url=run.url,project=config['wandb']['project'],
                        reason='Existing authentication only; curves and metrics; no source or datasets uploaded')
    except Exception as e:
        return None,dict(mode='local_CSV',reason='W&B unavailable; '+type(e).__name__+'; no retry or login prompt')


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--config',default=str(Path(__file__).with_name('config.json')))
    ap.add_argument('--out',required=True);ap.add_argument('--validate-only',action='store_true')
    args=ap.parse_args();cp=Path(args.config).resolve();config=json.loads(cp.read_text())
    out=Path(args.out).resolve();out.mkdir(parents=True,exist_ok=False)
    torch.set_num_threads(config['training']['threads']);torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    start=time.perf_counter(); data=load(config,cp.parent);folds,bstatus=splits(data,config)
    verification=replay(data)
    sources=dict(data['sources']); sources[str(cp)]=sha(cp)
    for p in Path(__file__).parent.glob('*.py'):sources[str(p.resolve())]=sha(p)
    schema=[dict(sensor=k[0],feature_key=k[1],unit=k[2],primary=k in data['primary']) for k in data['keys']]
    register=dict(version=config['version'],registered_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
        config=config,source_hashes=sources,raw_rows=data['raw_count'],steady_rows=len(data['rows']),
        healthy_rows=sum(r['fault_type']=='healthy' for r in data['rows']),target_schema=schema,
        split_B=bstatus,decision_replay=verification,folds=[dict(fold=f['name'],split=f['split'],
          **{part:[data['rows'][i]['case_id'] for i in f[part]] for part in ['train','val','test']}) for f in folds],
        preregistration_note='Grid, partitions and metrics fixed before fitting. Historical v1.10 results were already known; not a blind experimental preregistration.')
    write(out/'REGISTRATION.json',register)
    omissions=[]
    for r in data['rows']:
        for s in ['coast_down_time','fluid_leakage','length_measurement','oil_debris','oil_leakage','power','pressure','speed','temperature','vibration']:
            if not any(m.get('signed_delta') is not None for m in r[s]['measurements']) and r['fault_type']!='healthy':
                omissions.append(dict(case_id=r['case_id'],fault=r['fault_type'],sensor=s,
                    reason=r[s].get('reason'),coverage=r[s]['coverage']))
    pd.DataFrame(omissions).to_csv(out/'omitted_outputs.csv',index=False)
    if args.validate_only:
        print(json.dumps(dict(steady_rows=len(data['rows']),heads=len(schema),**verification,split_B=bstatus)))
        return
    hw=hardware()
    metadata=dict(hardware=hw,versions=dict(torch=torch.__version__,numpy=np.__version__,scipy=scipy.__version__,pandas=pd.__version__),
        contexts={
        'local_mlp':dict(hardware_ref='hardware',backend='PyTorch CPU eager, 1 thread',dtype='float32 network; float64 input/output scaling',
            training_batch='full fold partition; exact sizes in training_curves.csv',training_warmup=0,
            seed_repeats=len(config['seeds']),inference_batch_size=1,inference_warmup=config['benchmark']['warmup'],inference_repeats=config['benchmark']['repeats']),
        'local_interpolation':dict(hardware_ref='hardware',backend='NumPy/SciPy CPU',dtype='float64',
            training_batch='all available nodes in fold',training_warmup=0,seed_repeats=1,
            deterministic_seed_std=0,inference_batch_size=1,inference_warmup=config['benchmark']['warmup'],inference_repeats=config['benchmark']['repeats']),
        'historical_simulation':dict(hardware='GCP pump-nom; historical CPU/memory configuration not captured in cases.csv',
            backend='MATLAB v1.10 simulator, historical shared cloud load',dtype='not recorded in cases.csv',batch_size='1 case; parallel contention not standardized',
            warmup='not recorded',repeats='1 selected successful attempt per archived case',
            scope='wall_s includes stages and storage; excludes queue and other attempts; not a same-hardware speedup benchmark')})
    write(out/'metadata.json',metadata)
    run,wb=start_wandb(out,config);write(out/'wandb_status.json',wb)
    curves=[];selections=[];predictions=[];decisions=[];latency=[]
    # Phase 1: every hyperparameter choice is made using validation only. No test metric is computed.
    for fold in folds:
        trials=[]
        for grid_id,hp in enumerate(config['grid']):
            seed_results=[]
            for seed in config['seeds']:
                _,info=fit(data,fold['train'],fold['val'],hp,seed,config['training'])
                seed_results.append(dict(seed=seed,score=info['validation_score'],epoch=info['best_epoch']))
                for c in info['curve']:
                    row=dict(fold=fold['name'],stage='selection',grid_id=grid_id,seed=seed,
                        context_id='local_mlp',batch_size=info['train_n'],validation_n=info['val_n'],**c)
                    curves.append(row)
                    if run:run.log({**row,'fold':fold['name']})
            trials.append(dict(grid_id=grid_id,hyperparameters=hp,seed_results=seed_results,
                               mean_validation_score=float(np.mean([r['score'] for r in seed_results]))))
        selected=min(trials,key=lambda r:(r['mean_validation_score'],r['grid_id']))
        selections.append(dict(fold=fold['name'],trials=trials,selected=selected))
        pd.DataFrame(curves).to_csv(out/'training_curves.csv',index=False)
    write(out/'SELECTION_LOCK.json',dict(locked_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
        config_sha256=sha(cp),test_metrics_computed=False,selections=selections))
    lock_hash=sha(out/'SELECTION_LOCK.json')
    # Phase 2: refit selected configurations with train+validation, then access held-out predictions once.
    (out/'checkpoints').mkdir()
    for fold,selection in zip(folds,selections):
        ids=fold['train']+fold['val']; selected=selection['selected']
        baseline=Interpolator(data,ids)
        v,d=records(data,fold,'interpolation',0,baseline.predict(data['x'][fold['test']]),ids)
        predictions.extend(v);decisions.extend(d)
        representative=next(i for i in fold['test'] if data['rows'][i]['fault_type']=='unbalance')
        point=data['x'][[representative]]
        latency.append(dict(fold=fold['name'],model='interpolation',seed=0,context_id='local_interpolation',
                            benchmark_case_id=data['rows'][representative]['case_id'],**benchmark(baseline,point,config['benchmark'])))
        for chosen in selected['seed_results']:
            seed=chosen['seed']
            predictor,info=fit(data,ids,[],selected['hyperparameters'],seed,config['training'],epochs=chosen['epoch'])
            for c in info['curve']:
                row=dict(fold=fold['name'],stage='refit',grid_id=selected['grid_id'],seed=seed,
                    context_id='local_mlp',batch_size=info['train_n'],validation_n=0,**c)
                curves.append(row)
                if run:run.log(row)
            torch.save(dict(state_dict=predictor.model.state_dict(),mean=predictor.mean.tolist(),std=predictor.std.tolist(),
                scale=predictor.scale.tolist(),target_schema=schema,hyperparameters=selected['hyperparameters'],
                fold=fold['name'],seed=seed,config_sha256=sha(cp)),out/'checkpoints'/f"{fold['name']}_seed{seed}.pt")
            v,d=records(data,fold,'mlp',seed,predictor.predict(data['x'][fold['test']]),ids)
            predictions.extend(v);decisions.extend(d)
            latency.append(dict(fold=fold['name'],model='mlp',seed=seed,context_id='local_mlp',
                                benchmark_case_id=data['rows'][representative]['case_id'],**benchmark(predictor,point,config['benchmark'])))
    pd.DataFrame(curves).to_csv(out/'training_curves.csv',index=False)
    pd.DataFrame(predictions).to_csv(out/'predictions.csv',index=False)
    _,decision_df,seed_metrics,metrics,confusion=metric_tables(predictions,decisions)
    for name,df in [('decisions',decision_df),('metrics_per_seed',seed_metrics),('metrics',metrics),('confusion',confusion),('latency',pd.DataFrame(latency))]:
        df.to_csv(out/(name+'.csv'),index=False)
    timing=[]
    for r in data['rows']:
        t=data['timings'][r['case_id']]
        timing.append(dict(case_id=r['case_id'],fault=r['fault_type'],op=r['op'],severity=r['severity'],ambient_C=r['ambient_C'],
            context_id='historical_simulation',**{k:t.get(k) for k in ['wall_s','initialization_s','integration_s','balance_s','postprocess_s','storage_s','unattributed_overhead_s']}))
    pd.DataFrame(timing).to_csv(out/'simulation_timings.csv',index=False)
    unchanged={p:sha(p)==h for p,h in sources.items()}
    assert all(unchanged.values()) and sha(out/'SELECTION_LOCK.json')==lock_hash
    write(out/'VERIFICATION.json',dict(source_files_unchanged=unchanged,selection_lock_sha256=lock_hash,
        grid_search_rounds=1,post_test_tuning=False,cloud_contacted=False,simulation_executed=False,
        elapsed_s=time.perf_counter()-start,decision_replay=verification,completed_utc=dt.datetime.now(dt.timezone.utc).isoformat()))
    if run:
        for row in metrics[metrics.grouping.isin(['all','sensor'])].to_dict('records'):
            prefix='/'.join(str(row[k]) for k in ['split','model','grouping'])
            if row['grouping']=='sensor':prefix+='/'+str(row['sensor'])
            for m in ['nrmse_mean','nrmse_std','decision_accuracy_mean','decision_accuracy_std']:
                if pd.notna(row.get(m)):run.summary[prefix+'/'+m]=row[m]
        run.summary['metadata']=metadata
        run.summary['selection_lock_sha256']=lock_hash
        try:
            run.finish();wb['finish']='completed'
        except Exception as e:wb['finish']='local_CSV_preserved; '+type(e).__name__
        write(out/'wandb_status.json',wb)
    print(json.dumps(dict(status='COMPLETE',output=str(out),split_B=bstatus,elapsed_s=time.perf_counter()-start)))


if __name__=='__main__':main()
