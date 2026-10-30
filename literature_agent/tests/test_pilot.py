import json
from pathlib import Path
import tempfile
import unittest
from literature_agent.core import load_corpus
from literature_agent.pilot import prepare, predict_fixed, summarize
from literature_agent.models import Completion


class PilotTests(unittest.TestCase):
    def test_native_doc_id_and_conflicting_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'corpus.jsonl'
            p.write_text(json.dumps({'doc_id':123,'title':'Test','abstract':['Sentence.']}))
            self.assertEqual(load_corpus(p)[0]['id'],'123')
            p.write_text(json.dumps({'doc_id':123,'id':456,'title':'Test','abstract':['Sentence.']}))
            with self.assertRaises(ValueError):load_corpus(p)

    def test_sampling_is_reproducible_and_preserves_rationales(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            corpus=[{'doc_id':i,'title':'Study '+str(i),'abstract':['First.','Second.']} for i in range(9)]
            cases=[]
            for i in range(9):
                ev={} if i%3==2 else {str(i):[{'label':'SUPPORT' if i%3==0 else 'CONTRADICT','sentences':[0]}, {'label':'SUPPORT' if i%3==0 else 'CONTRADICT','sentences':[1]}]}
                cases.append({'id':i,'claim':'Claim '+str(i),'evidence':ev,'cited_doc_ids':[i]})
            (root/'corpus.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in corpus))
            (root/'claims_train.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in cases))
            _, selected, manifest=prepare(root,1)
            self.assertEqual(selected,prepare(root,1)[1])
            self.assertEqual(set(c['gold'] for c in selected),{'SUPPORTED','REFUTED','INCONCLUSIVE'})
            labeled=next(c for c in selected if c['gold']=='SUPPORTED')
            self.assertEqual(len(next(iter(labeled['gold_rationales'].values()))),2)

    def test_oracle_exposes_document_but_never_gold_sentences_or_label(self):
        class Model:
            def generate(self,messages,schema):
                self.messages=messages
                return Completion(json.dumps({'verdict':'INCONCLUSIVE','reason':'No evidence.','evidence':[],'limitations':[]}))
        case={'input':{'claim':'Test'},'oracle_document_ids':['1'],'gold':'SECRET_GOLD','gold_rationales':'SECRET_RATIONALE'}
        docs={'1':{'id':'1','title':'Study','sentences':['First.'],'text_source':'abstract','synthetic_demo':False,'url':'','content_sha256':'x'}}
        model=Model();r=predict_fixed(model,case,docs,'oracle',30000)
        self.assertEqual(r['status'],'completed')
        self.assertNotIn('SECRET_',json.dumps(model.messages))
        self.assertIn('First.',json.dumps(model.messages))

    def test_dry_run_never_reports_accuracy_and_errors_count_as_wrong(self):
        rows=[{'mode':'single','gold':'INCONCLUSIVE','status':'error','verdict':'INCONCLUSIVE','metrics':{'total_seconds':1}}]
        self.assertIsNone(summarize(rows,False)['single']['accuracy'])
        self.assertEqual(summarize(rows,True)['single']['accuracy'],0)


if __name__=='__main__':unittest.main()

class ResumeTests(unittest.TestCase):
    def test_interrupted_run_resumes_missing_cases_without_repeating_saved_error(self):
        from unittest.mock import patch
        from literature_agent.pilot import run
        from literature_agent.config import Settings
        cases=[{'question_id':str(i),'input':{'claim':'Claim '+str(i)},'gold':'INCONCLUSIVE','gold_documents':[]} for i in range(3)]
        calls=[]
        class Agent:
            interrupt=True
            def __init__(self,cfg):pass
            def verify(self,value,**kwargs):
                calls.append(value['claim'])
                if self.interrupt and value['claim']=='Claim 1': raise RuntimeError('interrupted')
                return {'status':'error' if value['claim']=='Claim 0' else 'dry_run','verdict':'INCONCLUSIVE',
                        'retrieved_documents':[],'metrics':{'total_seconds':0}}
        with tempfile.TemporaryDirectory() as tmp, patch('literature_agent.pilot.prepare',return_value=([],cases,{'seed':1})), patch('literature_agent.pilot.LiteratureAgent',Agent):
            cfg=Settings()
            with self.assertRaises(RuntimeError):run(tmp,tmp+'/out',cfg)
            saved=Path(tmp+'/out/predictions.jsonl').read_text()
            Agent.interrupt=False
            result=run(tmp,tmp+'/out',cfg,resume=True)
            self.assertEqual(calls,['Claim 0','Claim 1','Claim 1','Claim 2'])
            self.assertEqual(result['summary']['single']['n'],3)
            self.assertTrue(Path(tmp+'/out/predictions.jsonl').read_text().startswith(saved))
            self.assertEqual(Path(tmp+'/out/predictions.before-resume.jsonl').read_text(),saved)
            cfg.top_k=9
            with self.assertRaisesRegex(ValueError,'Session settings'):run(tmp,tmp+'/out',cfg,resume=True)

    def test_output_lock_blocks_concurrent_runner(self):
        from literature_agent.pilot import output_lock
        with tempfile.TemporaryDirectory() as tmp:
            with output_lock(tmp):
                with self.assertRaisesRegex(ValueError,'Another pilot'):
                    with output_lock(tmp):pass
