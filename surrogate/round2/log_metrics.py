"""One archival W&B upload from saved CSV. Never train or log case data."""
from pathlib import Path
import sys,os,json,contextlib,io,csv,math
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
OUT=BASE/'local_runs/v111_round2'
def rows(name):
    with (OUT/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def send():
    if os.environ.get('PUMP_LOG_WANDB') != '1':
        raise RuntimeError('Set PUMP_LOG_WANDB=1 to explicitly enable remote logging.')
    cfg=json.loads((HERE/'config.json').read_text())
    assert (OUT/'EVALUATION_LOCK.json').exists()
    os.environ.update(WANDB_DIR=str(OUT),WANDB_CACHE_DIR=str(OUT/'wandb_cache'),WANDB_DATA_DIR=str(OUT/'wandb_data'),WANDB_DISABLE_GIT='true')
    import wandb
    with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
        login=wandb.login(prompt=False,verify=False)
        if not login:raise RuntimeError('SDK unavailable')
        run=wandb.init(project=cfg['wandb']['project'],name='v111_round2',dir=str(OUT),mode='online',
            config={k:cfg[k] for k in ['version','grid','seeds','training','benchmark','methods','primary_split','transform','residual']},
            settings=wandb.Settings(init_timeout=40,x_disable_stats=True,disable_code=True,console='off',silent=True))
        info=dict(project=cfg['wandb']['project'],url=run.url,run_id=run.id,mode='online',finish='started')
        (OUT/'wandb_status.json').write_text(json.dumps(info,indent=2))
        curves=rows('training_curves.csv')
        for c in curves:
            tag=c['stage']+'/'+c['model']
            payload={k:c[k] for k in ['split','fold','model','stage']}
            payload.update({k:int(c[k]) for k in ['grid_id','seed','batch_size','epoch']})
            payload[tag+'/train_loss']=float(c['train_loss'])
            if c['validation_score']:payload[tag+'/validation_NRMSE']=float(c['validation_score'])
            run.log(payload)
        metrics=rows('metrics.csv')
        for r in metrics:
            if r['grouping'] not in ('all','sensor','fault','op','severity'):continue
            name='/'.join([r['split'],r['model'],r['grouping']]+([r[r['grouping']]] if r['grouping']!='all' else []))
            run.summary.update({name+'/'+k:float(r[k]) for k in ['nrmse_mean','nrmse_std','decision_accuracy_mean','decision_accuracy_std'] if r[k]})
        for r in rows('comparison.csv'):
            run.summary.update({r['split']+'/'+r['model']+'/'+k:float(r[k]) for k in ['mean_us','seed_std_us']})
        run.summary['metadata']=json.loads((OUT/'metadata.json').read_text())
        run.summary['selection_lock_sha256']=json.loads((OUT/'EVALUATION_LOCK.json').read_text())['selection_lock_sha256']
        run.summary['curve_rows']=len(curves)
        run.summary['agreement_scope']='archived thresholds and bounds only'
        # Aggregate breakdowns only. No case metadata, individual predictions, source or models.
        cols=['split','model','grouping','fault','op','severity','sensor','feature_key','nrmse_mean','nrmse_std','decision_accuracy_mean','decision_accuracy_std','n_cases_per_seed','decision_n_per_seed']
        table=[[((float(r[c]) if c in cols[8:] else r[c]) if r.get(c) else None) for c in cols] for r in metrics]
        run.log({'aggregate_metrics':wandb.Table(columns=cols,data=table)})
        run.finish()
        info.update(finish='completed',curves=len(curves),metric_groups=len(metrics))
        (OUT/'wandb_status.json').write_text(json.dumps(info,indent=2))
    print(json.dumps(info))
if __name__=='__main__':
    try:send()
    except Exception as exc:
        print('W&B logging failed at',type(exc).__name__,file=sys.stderr)
        sys.exit(1)
