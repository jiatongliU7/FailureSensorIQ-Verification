import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from workflow.run import main, parser, preflight, execute, matlab_pair

ROOT=Path(__file__).resolve().parents[2]
FIXTURES=Path(__file__).resolve().parent/'fixtures'
CLAIM=ROOT/'workflow/op05_unbalance_archive.json'


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)

    def args(self, *extra):
        return parser().parse_args(['run','--claim',str(CLAIM),'--simulation','saved','--literature','none',
            '--healthy-report',str(FIXTURES/'mcp-healthy.json'),'--fault-report',str(FIXTURES/'mcp-fault.json'),
            '--out',str(self.root/'run'),*extra])

    def runquiet(self,args):
        with contextlib.redirect_stdout(io.StringIO()):return execute(args)

    def test_saved_archive_chain_completes_without_claiming_live_acceptance(self):
        args=self.args();self.assertEqual(self.runquiet(args),0)
        summary=json.loads((self.root/'run/summary.json').read_text())
        self.assertEqual(summary['pipeline_status'],'COMPLETED');self.assertFalse(summary['full_acceptance_passed'])
        result=json.loads((self.root/'run/judgment.json').read_text())
        self.assertEqual(result['simulation']['source'],'archive_lookup')
        self.assertEqual(result['simulation']['detection'],'NOT_DETECTABLE')

    def test_missing_native_threshold_blocked_before_work(self):
        args=self.args('--claim',str(ROOT/'workflow/op05_unbalance.json'))
        self.assertEqual(self.runquiet(args),2)
        summary=json.loads((self.root/'run/summary.json').read_text())
        self.assertEqual(summary['pipeline_status'],'BLOCKED')
        self.assertFalse((self.root/'run/healthy.json').exists())

    def test_live_mode_does_not_silently_fall_back_to_dry_run(self):
        args=self.args('--literature','live','--literature-config',str(ROOT/'literature_agent/examples/config.local.json'))
        self.assertIn('MODEL_CONFIG',{e['code'] for e in preflight(args,json.loads(CLAIM.read_text()))['issues']})
        self.assertEqual(self.runquiet(args),2)

    def test_remote_model_requires_configuration_and_credential_without_printing_secret(self):
        config=self.root/'config.json';config.write_text(json.dumps({'model_backend':'openai_compatible','model':'actual-model','model_base_url':'https://example.invalid/v1'}))
        args=self.args('--literature','live','--literature-config',str(config))
        with patch.dict(os.environ,{'LIT_MODEL_API_KEY':''}):
            result=preflight(args,json.loads(CLAIM.read_text()))
        self.assertIn('MODEL_CREDENTIAL',{e['code'] for e in result['issues']})

    def test_matlab_missing_and_archive_policy_reported(self):
        args=self.args('--simulation','matlab','--matlab','missing-matlab-acceptance')
        issues=preflight(args,json.loads(CLAIM.read_text()))['issues']
        self.assertTrue({'MATLAB','THRESHOLD'} <= {e['code'] for e in issues})

    def test_partial_archive_is_blocked_not_success_exit(self):
        fault=json.loads((FIXTURES/'mcp-fault.json').read_text());fault['status']='PARTIAL'
        path=self.root/'partial.json';path.write_text(json.dumps(fault))
        self.assertEqual(self.runquiet(self.args('--fault-report',str(path))),2)
        result=json.loads((self.root/'run/summary.json').read_text())
        self.assertEqual(result['pipeline_status'],'BLOCKED')

    def test_evidence_requires_manual_review_before_simulation(self):
        claim=json.loads(CLAIM.read_text());report={'input':claim['literature_input'],'status':'completed','verdict':'SUPPORTED','run_id':'saved-run','errors':[],
            'evidence':[{'evidence_id':'e1','stance':'SUPPORTS','quotes':[{'text':'Test quotation, not scientific evidence.'}]}]}
        path=self.root/'literature.json';path.write_text(json.dumps(report))
        args=self.args('--literature','saved','--literature-report',str(path))
        self.assertEqual(self.runquiet(args),2)
        self.assertTrue((self.root/'run/review-needed.json').exists());self.assertFalse((self.root/'run/healthy.json').exists())
        review=self.root/'review.json';review.write_text(json.dumps({'claim_id':claim['claim_id'],'report_run_id':'saved-run','applicable_evidence_ids':['e1']}))
        args.out=str(self.root/'reviewed');args.review=str(review)
        self.assertEqual(self.runquiet(args),0)
        result=json.loads((self.root/'reviewed/judgment.json').read_text())
        self.assertEqual(result['final'],{'verdict':'SUPPORTED','basis':'literature_only'})
        self.assertFalse(json.loads((self.root/'reviewed/summary.json').read_text())['full_acceptance_passed'])

    def test_model_policy_preserves_all_verdicts_and_conflicts(self):
        claim=json.loads(CLAIM.read_text())
        for verdict,stances,expected in [
            ('SUPPORTED',['SUPPORTS'],'SUPPORTED'),
            ('REFUTED',['CONTRADICTS'],'REFUTED'),
            ('INCONCLUSIVE',['SUPPORTS'],'INCONCLUSIVE'),
            ('SUPPORTED',['SUPPORTS','CONTRADICTS'],'INCONCLUSIVE'),
            ('SUPPORTED',['BACKGROUND'],'INCONCLUSIVE')]:
            with self.subTest(verdict=verdict,stances=stances):
                report={'input':claim['literature_input'],'status':'completed','verdict':verdict,
                        'run_id':'model-policy-test','errors':[],
                        'evidence':[{'evidence_id':str(i),'stance':stance,'quotes':[{'text':'Test fixture only.'}]}
                                    for i,stance in enumerate(stances)]}
                path=self.root/'literature.json';path.write_text(json.dumps(report))
                args=self.args('--literature','saved','--literature-report',str(path),'--review-policy','model')
                args.out=str(self.root/('run'+verdict+''.join(stances)))
                self.assertEqual(self.runquiet(args),0)
                result=json.loads((Path(args.out)/'judgment.json').read_text())
                self.assertEqual(result['final']['verdict'],expected)
                self.assertEqual(result['literature']['scope_assessment'],'MODEL_ONLY_NOT_HUMAN_REVIEWED')
                review=json.loads((Path(args.out)/'review.json').read_text())
                self.assertFalse(review['human_domain_validation'])

    def test_model_policy_cannot_promote_empty_or_synthetic_quotes(self):
        claim=json.loads(CLAIM.read_text())
        report={'input':claim['literature_input'],'status':'completed','verdict':'SUPPORTED',
                'run_id':'invalid-quotes','errors':[],'evidence':[
                    {'evidence_id':'empty','stance':'SUPPORTS','quotes':[]},
                    {'evidence_id':'synthetic','stance':'SUPPORTS','synthetic_demo':True,'quotes':[{'text':'Synthetic fixture.'}]}]}
        path=self.root/'literature.json';path.write_text(json.dumps(report))
        args=self.args('--literature','saved','--literature-report',str(path),'--review-policy','model')
        self.assertEqual(self.runquiet(args),0)
        result=json.loads((Path(args.out)/'judgment.json').read_text())
        self.assertEqual(result['final']['verdict'],'INCONCLUSIVE')
        self.assertEqual(result['literature']['applicable_evidence_ids'],[])

    def test_live_receipt_can_resume_after_review_and_rejects_tampering(self):
        import hashlib
        claim=json.loads(CLAIM.read_text());source=self.root/'prior';source.mkdir()
        report={'input':claim['literature_input'],'status':'completed','verdict':'INCONCLUSIVE','run_id':'live-prior',
                'evidence':[], 'model_calls':[{'fixture_only':True}]}
        path=source/'literature.json';path.write_text(json.dumps(report))
        receipt={'origin':'live','model_backend':'ollama','model':'test-only','run_id':'live-prior',
                 'report_sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
        (source/'literature-receipt.json').write_text(json.dumps(receipt))
        args=self.args('--literature','live','--resume-literature',str(source))
        self.assertTrue(preflight(args,claim)['ready'])
        self.assertEqual(self.runquiet(args),0)
        self.assertFalse(json.loads((self.root/'run/summary.json').read_text())['full_acceptance_passed'])
        path.write_text(path.read_text()+' ')
        self.assertIn('RESUME_RECEIPT',{e['code'] for e in preflight(args,claim)['issues']})

    def test_invalid_threshold_bounds_blocked_before_matlab(self):
        claim=json.loads((ROOT/'workflow/op05_unbalance.json').read_text())
        claim['simulation'].update(threshold=.01,threshold_source='test',threshold_numerical_bounds=[.02,.03])
        args=self.args()
        self.assertIn('THRESHOLD',{e['code'] for e in preflight(args,claim)['issues']})

    def test_wrong_review_run_cannot_authorize_evidence(self):
        claim=json.loads(CLAIM.read_text());report={'input':claim['literature_input'],'status':'completed','verdict':'INCONCLUSIVE','run_id':'right','evidence':[]}
        path=self.root/'report.json';path.write_text(json.dumps(report))
        review=self.root/'review.json';review.write_text(json.dumps({'claim_id':claim['claim_id'],'report_run_id':'wrong','applicable_evidence_ids':[]}))
        self.assertEqual(self.runquiet(self.args('--literature','saved','--literature-report',str(path),'--review',str(review))),2)

    def test_cli_blocked_exit_code_and_manifest(self):
        out=self.root/'cli-blocked'
        result=subprocess.run([sys.executable,'-B','-m','workflow.run','run','--claim',str(ROOT/'workflow/op05_unbalance.json'),
            '--simulation','saved','--healthy-report',str(FIXTURES/'mcp-healthy.json'),'--fault-report',str(FIXTURES/'mcp-fault.json'),
            '--literature','none','--out',str(out)],cwd=ROOT,text=True,capture_output=True,timeout=15)
        self.assertEqual(result.returncode,2,result.stdout+result.stderr)
        self.assertEqual(json.loads((out/'summary.json').read_text())['pipeline_status'],'BLOCKED')

    def test_unexpected_execution_error_is_redacted_and_never_completed(self):
        with patch('workflow.run.simulation_result',side_effect=RuntimeError('SECRET_SENTINEL')):
            self.assertEqual(self.runquiet(self.args()),1)
        text=(self.root/'run/summary.json').read_text()
        self.assertNotIn('SECRET_SENTINEL',text)
        self.assertEqual(json.loads(text)['pipeline_status'],'FAILED')

    def test_direct_judge_cli_accepts_exact_mcp_reports(self):
        path=self.root/'judge.json'
        result=subprocess.run([sys.executable,'-B',str(ROOT/'workflow/judge.py'),'--claim',str(CLAIM),
            '--healthy',str(FIXTURES/'mcp-healthy.json'),'--fault',str(FIXTURES/'mcp-fault.json'),'--output',str(path)],
            cwd=ROOT,capture_output=True,text=True,timeout=15)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(path.read_text())['simulation']['detection'],'NOT_DETECTABLE')

    def test_failed_matlab_receipt_stops_before_fault_case(self):
        from workflow.run import Blocked
        args=self.args('--simulation','matlab','--matlab','fake-matlab')
        spec=json.loads(CLAIM.read_text())['simulation'];out=self.root/'failed-matlab';out.mkdir()
        def invoked(command,**kwargs):
            (out/'healthy-native.json').write_text(json.dumps({'execution_status':'FAILED','run_status':'SOLVER_FAILED'}))
            return subprocess.CompletedProcess(command,0)
        with patch('workflow.run.subprocess.run',side_effect=invoked) as invoke:
            with self.assertRaises(Blocked):matlab_pair(spec,out,args)
            self.assertEqual(invoke.call_count,1)
        self.assertTrue((out/'healthy-native.json').exists())
        self.assertFalse((out/'fault-request.json').exists())

    def test_no_overwrite_previous_run(self):
        args=self.args();self.assertEqual(self.runquiet(args),0)
        with self.assertRaises(FileExistsError):self.runquiet(args)

    def test_matlab_invocation_contract_and_receipt_checks(self):
        args=self.args('--simulation','matlab','--matlab','fake-matlab')
        spec=json.loads(CLAIM.read_text())['simulation'];out=self.root/'matlab';out.mkdir()
        calls=[]
        def invoked(command,**kwargs):
            label='healthy' if not calls else 'fault';calls.append((command,kwargs))
            (out/f'{label}-native.json').write_text(json.dumps({'execution_status':'FINISHED','run_status':'SUCCESS'}))
            return subprocess.CompletedProcess(command,0)
        with patch('workflow.run.subprocess.run',side_effect=invoked):
            reports=matlab_pair(spec,out,args)
        self.assertEqual(len(reports),2)
        self.assertEqual(calls[0][0][:2],['fake-matlab','-batch'])
        self.assertNotIn('shell',calls[0][1])
        h=json.loads((out/'healthy-request.json').read_text());f=json.loads((out/'fault-request.json').read_text())
        self.assertEqual(h['severity'],0);self.assertEqual(f['severity'],1);self.assertNotEqual(h['run_id'],f['run_id'])
        self.assertIn(sys.executable,calls[0][0][2])

    @unittest.skipUnless(__import__('importlib').util.find_spec('mcp'), 'Install workflow requirements for real MCP integration')
    def test_real_mcp_stdio_to_judge_entrypoint(self):
        cmd=[sys.executable,'-B','-m','workflow.run','run','--claim',str(CLAIM),'--simulation','mcp','--literature','none','--out',str(self.root/'mcp')]
        result=subprocess.run(cmd,cwd=ROOT,text=True,capture_output=True,timeout=45)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        report=json.loads((self.root/'mcp/judgment.json').read_text())
        self.assertEqual(report['simulation']['detection'],'NOT_DETECTABLE')
        self.assertEqual(report['simulation']['threshold_policy'],'archive')
        self.assertFalse(report['simulation']['simulation_executed'])


if __name__=='__main__':unittest.main()
