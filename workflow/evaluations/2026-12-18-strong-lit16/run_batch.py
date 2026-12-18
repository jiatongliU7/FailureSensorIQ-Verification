"""Fresh strong-model evaluation on the 16 historical relation tuples."""
from pathlib import Path
from datetime import datetime,timezone
from dataclasses import asdict
from concurrent.futures import ThreadPoolExecutor
import argparse,copy,hashlib,json,os,shutil,sqlite3,ssl,sys,threading,time,urllib.request,urllib.error

B=Path(__file__).resolve().parent
REPO=Path(os.environ.get('LIT_BATCH_REPO',str(B.parent/'dual-mode-e2e-20261217/repo')))
sys.path.insert(0,str(REPO/'literature_agent'))
from literature_agent.agent import LiteratureAgent
from literature_agent.config import Settings
from literature_agent.models import HTTPModel
from literature_agent.index import LocalSearch
from literature_agent.core import digest
from literature_agent.prepare_parameters import prepare_plan
from literature_agent.source_artifacts import register_artifact_root

MODEL='deepseek-ai/DeepSeek-V4-Pro-0813';BASE='https://api.siliconflow.com/v1'
LOCK=threading.Lock();RATE=threading.Lock();SLOTS=threading.BoundedSemaphore(2)
COUNTER=0;NEXT=0.;INTERVAL=5.;CREDIT_STOP=False
def now():return datetime.now(timezone.utc).isoformat()
def save(p,v):
    p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix(p.suffix+'.tmp');tmp.write_text(json.dumps(v,indent=2,ensure_ascii=False,allow_nan=False)+'\n');tmp.replace(p)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def key():return json.loads((B/'private/provider.json').read_text())['api_key']

class Transport:
    def __init__(self,out):self.out=out;self.calls=0
    def json(self,url,*,payload,headers=None):
        global COUNTER,NEXT,INTERVAL,CREDIT_STOP
        assert url==BASE+'/chat/completions'
        payload={**payload,'enable_thinking':False}
        for retry in range(3):
            with SLOTS:
                with RATE:
                    if CREDIT_STOP:raise RuntimeError('Provider credit exhausted; no further calls made')
                    time.sleep(max(0,NEXT-time.monotonic()));NEXT=time.monotonic()+INTERVAL
                    with LOCK:
                        if COUNTER>=1200:raise RuntimeError('Global fresh HTTP budget exhausted')
                        COUNTER+=1;idx=COUNTER;self.calls+=1
                token=key();started=now();tick=time.perf_counter()
                request=urllib.request.Request(url,data=json.dumps(payload).encode(),headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
                try:
                    with urllib.request.urlopen(request,timeout=240,context=ssl.create_default_context()) as r:record={'http_status':r.status,'response':json.load(r)}
                except urllib.error.HTTPError as e:
                    raw=e.read().decode(errors='replace').replace(token,'[REDACTED]')
                    try:error=json.loads(raw)
                    except ValueError:error={'message':raw[:300]}
                    record={'http_status':e.code,'error':error}
                except Exception as e:record={'http_status':None,'error':{'type':type(e).__name__}}
                record.update(started_at=started,seconds=time.perf_counter()-tick,request=payload,attempt=idx,retry=retry)
                save(self.out/f'model-{idx:04d}.json',record)
            print(json.dumps({'event':'http','task':str(self.out.relative_to(B)),'attempt':idx,'status':record['http_status'],'seconds':round(record['seconds'],2)}),flush=True)
            status=record['http_status']
            if status==200:return record['response']
            if status==402:CREDIT_STOP=True
            if status==429 and retry<2:
                with RATE:INTERVAL=max(INTERVAL,10.)
                time.sleep(10*(retry+1));continue
            raise RuntimeError('Provider HTTP '+str(status))

def execute(mode,case,corpus):
    identity=case['weak_prepare_id'];out=B/'runs'/mode/identity
    if (out/'summary.json').exists():return json.loads((out/'summary.json').read_text())
    out.mkdir(parents=True,exist_ok=True);tick=time.perf_counter();transport=Transport(out)
    cfg=Settings(data_dir=str(out/'store'),sources=['local'],search_fallback_sources=[],
        model_backend='openai_compatible',model=MODEL,model_base_url=BASE,response_format='json_schema',
        model_extra={'temperature':0,'max_tokens':8192},timeout=240,search_timeout=30,model_cache=False,
        fetch_fulltext=mode=='prepare',max_search_rounds=10 if mode=='prepare' else 3,
        max_total_queries=50 if mode=='prepare' else 9,max_queries=5 if mode=='prepare' else 3,
        per_source_limit=5,top_k=2 if mode=='prepare' else 3,workers=4,max_search_concurrency=4,
        max_model_concurrency=2,max_context_chars=42000,chunks_per_document=2 if mode=='prepare' else 1,
        max_model_calls=128 if mode=='prepare' else 24,prepare_field_batch_size=16,model_min_interval_seconds=0)
    cfg.validate();save(out/'settings.json',asdict(cfg));save(out/'case.json',case)
    model=HTTPModel(cfg,transport=transport);model.identity=digest({'native_identity':model.identity,'enable_thinking':False})
    agent=LiteratureAgent(cfg,model=model,providers=[LocalSearch(copy.deepcopy(corpus),cache_size=256)])
    with agent.store.connect() as db:
        old=sqlite3.connect('file:'+str(B/'seed.sqlite3')+'?mode=ro',uri=True)
        for row in old.execute('SELECT key,value,expires FROM cache'):
            if row[2]>time.time():db.execute('INSERT OR REPLACE INTO cache VALUES (?,?,?)',row)
        old.close()
    try:
        if mode=='verify':
            value=case['verify_input'];save(out/'input.json',value);report=agent.verify(value);name='literature'
        else:
            value=case['prepare_input'];selection=json.loads((B/'selection.json').read_text())
            for c in selection['chart_inputs']:c['source_pdf']=str(B/c['source_pdf'])
            target=prepare_plan(value,selection)['evidence_plan']['target_case']['case_id']
            for fid,r in selection['protocol_inputs'].items():r['scope']={'target_case_id':target};r['record_id']='S62-explicit-OP05-L3:'+fid
            save(out/'input.json',{'relation':value,'simulation_config':selection})
            report=agent.prepare_simulation(value,simulation_config=selection);name='preparation'
        save(out/(name+'.json'),report)
        save(out/(name+'-receipt.json'),{'origin':'live','model':MODEL,'model_backend':cfg.model_backend,'run_id':report['run_id'],'report_sha256':sha(out/(name+'.json'))})
        summary={'mode':mode,'id':identity,'weak_verify_id':case['weak_verify_id'],'status':report['status'],'stop_reason':report['stop_reason'],'wall_s':time.perf_counter()-tick,'fresh_http_attempts':transport.calls,'model_calls':len(report.get('model_calls',[])),'errors':report.get('errors',[]),'metrics':report['metrics'],'simulator_executed':False,'registered_fallback':False,'report_sha256':sha(out/(name+'.json'))}
        if mode=='verify':summary.update(verdict=report['verdict'],evidence=len(report['evidence']),stances=[e['stance'] for e in report['evidence']])
        else:
            h=report['simulation_handoff'];summary.update(literature=len(h['literature_parameter_fields'])+len(h['digitized_parameter_fields']),literal=len(h['literature_parameter_fields']),digitized=len(h['digitized_parameter_fields']),input_groups=h['input_groups'],missing=len(h['missing']),required=h['required_parameter_count'] if 'required_parameter_count' in h else sum(g['required'] for g in h['input_groups'].values()),evidence_ready=h['evidence_ready'],ready_to_simulate=h['ready_to_simulate'],raw_candidates=len(report['parameter_candidates']))
        assert not report['metrics'].get('model_cache_hits',0)
    except Exception as e:
        summary={'mode':mode,'id':identity,'weak_verify_id':case['weak_verify_id'],'status':'EXECUTION_ERROR','error_type':type(e).__name__,'error':str(e).replace(key(),'[REDACTED]')[:500],'wall_s':time.perf_counter()-tick,'fresh_http_attempts':transport.calls,'simulator_executed':False}
    save(out/'summary.json',summary);print(json.dumps({'event':'relation_finished','mode':mode,'id':identity,'status':summary['status'],'http':transport.calls}),flush=True);return summary

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--dry-plan',action='store_true');args=parser.parse_args()
    cases=json.loads((B/'cases.json').read_text());corpus=[json.loads(x) for x in (B/'corpus.jsonl').read_text().splitlines()]
    assert len(cases)==16 and len(corpus)==128 and len({x['weak_verify_id'] for x in cases})==16
    assert all(set(c['verify_input'])<=set(['claim','asset','fault','sensor','conditions','question_id']) for c in cases)
    if args.dry_plan:
        for case in cases:
            selection=json.loads((B/'selection.json').read_text());assert prepare_plan(case['prepare_input'],selection)['supported']
        print(json.dumps({'relations':16,'tasks':32,'corpus':128,'all_prepare_plans_supported':True,'paid_calls':0}));return
    register_artifact_root(B/'source-pdfs');started=now();save(B/'BATCH_STATUS.json',{'status':'RUNNING','started_utc':started,'relations':16,'tasks':32,'simulator_executed':False})
    def mode_run(mode):return [execute(mode,c,corpus) for c in cases]
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures={mode:pool.submit(mode_run,mode) for mode in ['verify','prepare']};results={mode:f.result() for mode,f in futures.items()}
    save(B/'BATCH_RESULTS.json',{'started_utc':started,'finished_utc':now(),'relations':16,'tasks':32,'fresh_http_attempts':COUNTER,'results':results,'simulator_executed':False,'all_tasks_recorded':all(len(v)==16 for v in results.values())})
    save(B/'BATCH_STATUS.json',{'status':'COMPLETED','finished_utc':now(),'results_file':'BATCH_RESULTS.json','fresh_http_attempts':COUNTER,'simulator_executed':False})
if __name__=='__main__':main()
