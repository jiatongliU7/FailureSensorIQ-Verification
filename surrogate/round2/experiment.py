"""Single evaluation round. Exclusive run folder and one durable test prediction pass."""
import csv, datetime as dt, json, sys, time
from pathlib import Path
import numpy as np
import pandas as pd
import torch, scipy
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
OUT=BASE/'local_runs/v111_round2'
sys.path.insert(0,str(BASE))
from run import hardware,write
from data import load,sha,splits,SENSORS,FAULTS,OPS,scales
from evaluate import records,replay,benchmark
from methods import Partition

def now():return dt.datetime.now(dt.timezone.utc).isoformat()
def read(p):return json.loads(p.read_text())
def context(name):return 'local_'+name

def prepare():
    cfg=read(HERE/'config.json')
    first_cfg=read(BASE/'config.json')
    first=load(first_cfg,BASE)
    previous=dict(config=first_cfg,source_hashes=first['sources'],target_schema=[
        dict(sensor=k[0],feature_key=k[1],unit=k[2],primary=k in first['primary']) for k in first['keys']])
    assert len(first['rows'])==225
    for k in ['grid','seeds','training','benchmark','split_A_validation','split_B','metric','interpolation','model_version']:
        assert cfg[k]==previous['config'][k]
    assert all(sha(p)==h for p,h in previous['source_hashes'].items())
    data=load(cfg,BASE)
    folds,enabled=splits(data,cfg)
    assert enabled['enabled'] and len(folds)==10
    spec=[dict(sensor=k[0],feature_key=k[1],unit=k[2],primary=k in data['primary']) for k in data['keys']]
    assert spec==previous['target_schema'] and len(data['rows'])==351
    for fold in folds:
        tr,va,te=[fold[k] for k in ['train','val','test']]
        assert not (set(tr)&set(va) or set(tr)&set(te) or set(va)&set(te))
        rows=data['rows']
        if fold['split']=='B':
            assert (len(tr),len(va),len(te))==(120,15,63)
            assert all(rows[i]['ambient_C']==25 and rows[i]['fault_type']!='bearing_damage' for i in tr+va+te)
            assert all(rows[i]['severity']==2 for i in te)
            assert all(rows[i]['severity'] in (0,1,3) for i in tr+va)
            assert {rows[i]['op'] for i in va}=={'OP05'} and all(rows[i]['op']!='OP05' for i in tr)
        else:
            assert (len(tr),len(va),len(te))==(273,39,39)
            for ids in [tr,va,te]:
                assert {rows[i]['healthy_id'] for i in ids}<={rows[i]['case_id'] for i in ids}
            assert len({rows[i]['op'] for i in te})==1
    return cfg,data,sorted(folds,key=lambda f:f['split']!='B'),spec

def metadata(cfg):
    ctx={}
    for m in cfg['methods']:
        engine='NumPy/SciPy CPU float64' if m=='interpolation' else 'PyTorch CPU eager single thread float32, input/output transforms float64'
        if m.startswith('residual'):engine+=' + NumPy/SciPy CPU float64 baseline'
        ctx[context(m)]=dict(hardware='hardware',backend_and_dtype=engine,training_batch='entire partition, size in training_curves.csv' if m!='interpolation' else 'training nodes',
            training_warmup=0,seeds=cfg['seeds'] if m!='interpolation' else [0],inference=cfg['benchmark'])
    ctx['historical_simulation']=dict(hardware='GCP pump-nom, shared CPU; detailed environment not recorded per cases.csv row',
             backend='MATLAB v1.10, original wall_s',dtype='not recorded in cases.csv',batch_size='one case, concurrent workers',warmup='not recorded',repeats=1)
    return dict(hardware=hardware(),contexts=ctx,versions=dict(torch=torch.__version__,numpy=np.__version__,scipy=scipy.__version__,pandas=pd.__version__))

def main():
    cfg,data,folds,schema=prepare()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    start=time.perf_counter()
    sources=dict(data['sources'])
    for p in [HERE/n for n in ['methods.py','experiment.py','tables.py','config.json']]+[BASE/n for n in ['run.py','evaluate.py','data.py','models.py']]:
        sources[str(p)]=sha(p)
    # The release contains the round-one summary. Detailed tables stay in the local archive.
    original={str(p):sha(p) for p in [BASE/'config.json', BASE/'runs/v110_round1/SUMMARY.md']}
    assert all(sha(p)==h for p,h in original.items())
    check=replay(data)
    OUT.mkdir(parents=True,exist_ok=False)
    write(OUT/'REGISTRATION.json',dict(registered_utc=now(),config=cfg,source_hashes=sources,
        target_schema=schema,steady=351,healthy=27,decision_replay=check,folds=[dict(name=f['name'],split=f['split'],
            **{k:[data['rows'][i]['case_id'] for i in f[k]] for k in ('train','val','test')}) for f in folds]))
    write(OUT/'metadata.json',metadata(cfg))
    (OUT/'checkpoints').mkdir()
    choices={};transforms=[];models=cfg['methods'][1:]
    curvefile=(OUT/'training_curves.csv').open('x',newline='')
    writer=csv.DictWriter(curvefile,fieldnames='stage split fold model grid_id seed batch_size validation_n context_id epoch train_loss validation_score'.split())
    writer.writeheader()
    def curves(phase,fold,m,g,seed,info):
        for row in info['curve']:
            writer.writerow(dict(stage=phase,split=fold['split'],fold=fold['name'],model=m,grid_id=g,seed=seed,
                batch_size=info['train_n'],validation_n=info['val_n'],context_id=context(m),**row))
        curvefile.flush()
    def save_transforms(phase,fold,part):
        for m,(_,fac,sc) in part.targets.items():
            for j,k in enumerate(data['keys']):
                transforms.append(dict(stage=phase,fold=fold['name'],model=m,sensor=k[0],feature_key=k[1],
                    signed_log_reference=fac[j],applied=bool(fac[j]),training_target_scale=sc[j],context_id=context(m)))
    for fold in folds:
        part=Partition(data,fold['train'],fold['val'],cfg)
        save_transforms('selection',fold,part)
        choices[fold['name']]={}
        for m in models:
            trials=[]
            for gid,hp in enumerate(cfg['grid']):
                results=[]
                for seed in cfg['seeds']:
                    _,info=part.train(m,hp,seed)
                    curves('selection',fold,m,gid,seed,info)
                    results.append(dict(seed=seed,epoch=info['best_epoch'],score=info['validation_score']))
                trials.append(dict(grid_id=gid,hp=hp,seeds=results,score=float(np.mean([z['score'] for z in results]))))
            choices[fold['name']][m]=dict(trials=trials,selected=min(trials,key=lambda t:(t['score'],t['grid_id'])))
    lock=OUT/'SELECTION_LOCK.json'
    write(lock,dict(locked_utc=now(),test_metrics_computed=False,config_sha256=sources[str(HERE/'config.json')],choices=choices))
    locked=sha(lock)
    choices=read(lock)['choices']
    latency=[];events=[]
    # Store held-out outputs before reporting, including the test input identity and training normalization.
    def score(fold,m,seed,pred,ids):
        x=data['x'][fold['test']]
        values=pred.predict(x)
        keep=np.isfinite(data['y'][fold['test']])
        assert np.isfinite(values[keep]).all()
        filename=fold['name']+'_'+m+'_'+str(seed)
        with (OUT/'heldout'/f'{filename}.npz').open('xb') as f:
            np.savez_compressed(f,test_ids=fold['test'],prediction=values,scale=scales(data,ids))
        events.append(dict(fold=fold['name'],model=m,seed=seed,n=len(values),time=now()))
        i=next(i for i in fold['test'] if data['rows'][i]['fault_type']=='unbalance')
        latency.append(dict(split=fold['split'],fold=fold['name'],model=m,seed=seed,context_id=context(m),
            benchmark_case_id=data['rows'][i]['case_id'],**benchmark(pred,data['x'][[i]],cfg['benchmark'])))
    (OUT/'heldout').mkdir()
    for fold in folds:
        ids=fold['train']+fold['val']
        part=Partition(data,ids,[],cfg)
        save_transforms('refit',fold,part)
        score(fold,'interpolation',0,part.base,ids)
        for m in models:
            choice=choices[fold['name']][m]['selected']
            for r in choice['seeds']:
                seed=r['seed']
                net,info=part.train(m,choice['hp'],seed,epochs=r['epoch'])
                curves('refit',fold,m,choice['grid_id'],seed,info)
                torch.save(dict(state_dict=net.model.state_dict(),mean=net.mean.tolist(),std=net.std.tolist(),scale=net.scale.tolist(),
                    log_reference=getattr(net,'factors',np.zeros_like(net.scale)).tolist(),
                    model=m,hp=choice['hp'],epoch=r['epoch'],schema=schema,fold=fold['name'],seed=seed,lock=locked),
                    OUT/'checkpoints'/f"{fold['name']}_{m}_{seed}.pt")
                score(fold,m,seed,net,ids)
        pd.DataFrame(latency).to_csv(OUT/'latency.csv',index=False)
    curvefile.close()
    pd.DataFrame(transforms).to_csv(OUT/'transforms.csv',index=False)
    assert len(events)==len(set((r['fold'],r['model'],r['seed']) for r in events))==210
    assert all(sha(p)==h for p,h in {**original,**sources}.items()) and sha(lock)==locked
    write(OUT/'EVALUATION_LOCK.json',dict(finished_utc=now(),events=events,selection_lock_sha256=locked,
        elapsed_s=time.perf_counter()-start,original_files_unchanged=len(original),sources_unchanged=True,
        simulations_run=0,training_rounds=1,post_test_tuning=False,heldout_hashes={p.name:sha(p) for p in (OUT/'heldout').glob('*.npz')}))
    print('Single round complete. 210 held-out files, 200 neural refits.',flush=True)

if __name__=='__main__':main()
