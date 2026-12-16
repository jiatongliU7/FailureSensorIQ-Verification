"""Export contract tests with real saved values and explicitly synthetic execution receipts."""
import copy
import contextlib
import io
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from workflow.native_export import read_export
from workflow.run import parser,preflight,execute

ROOT=Path(__file__).resolve().parents[2]


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.receipt=dict(schema_version='1.0',producer='workflow.run_matlab_online',execution_mode='new_native_pair',
            status='COMPLETED',matlab_version='synthetic receipt for contract test only',started_utc='test-start',finished_utc='test-finish',reports={})
        for label,name in [('healthy','healthy'),('fault','unbalance_L1')]:
            report=json.loads((ROOT/'pump_simulator/examples/results'/f'case_{name}_OP05.output.json').read_text())
            # Synthetic code digests only for export-contract tests; values/validation remain real saved data.
            report['provenance']={'files':[{'path':p,'sha256':'0'*64} for p in ['src/v8_run.m','src/vs_case.m','src/python/case_features.py']]}
            report['scenario']={'id':report['request']['scenario_id'],'values':{'fixture_only':1}}
            raw=json.dumps(report).encode()
            (self.root/f'{label}.json').write_bytes(raw)
            self.receipt['reports'][label]=dict(file=f'{label}.json',sha256=hashlib.sha256(raw).hexdigest(),run_id=json.loads(raw)['request']['run_id'])
        self.save()
    def save(self):
        (self.root/'native_receipt.json').write_text(json.dumps(self.receipt))
    def test_matching_export_is_read_without_changing_status_or_validation(self):
        (h,f),receipt=read_export(self.root)
        self.assertFalse(h['realPumpValidated']);self.assertFalse(f['realPumpValidated'])
        self.assertEqual(receipt,self.receipt)
    def test_tampering_missing_or_failed_export_rejected(self):
        raw=(self.root/'fault.json').read_bytes();(self.root/'fault.json').write_bytes(raw+b' ')
        with self.assertRaises(ValueError):read_export(self.root)
        (self.root/'fault.json').write_bytes(raw)
        self.receipt['status']='FAILED';self.save()
        with self.assertRaises(ValueError):read_export(self.root)
    def test_external_reference_and_wrong_run_id_rejected(self):
        self.receipt['reports']['fault']['file']='../outside.json';self.save()
        with self.assertRaises(ValueError):read_export(self.root)
        self.receipt['reports']['fault']['file']='fault.json';self.receipt['reports']['fault']['run_id']='different';self.save()
        with self.assertRaises(ValueError):read_export(self.root)
    def test_export_to_judge_pipeline_preserves_external_execution_origin(self):
        out=self.root/'run'
        args=parser().parse_args(['run','--claim',str(ROOT/'workflow/op05_unbalance_registered.json'),
            '--simulation','online-export','--native-export',str(self.root),'--literature','none','--out',str(out)])
        with contextlib.redirect_stdout(io.StringIO()):self.assertEqual(execute(args),0)
        summary=json.loads((out/'summary.json').read_text())
        self.assertFalse(summary['full_acceptance_passed'])
        self.assertFalse(summary['stages'][-1]['simulation_executed'])
        self.assertTrue(summary['stages'][-1]['external_native_receipt_verified'])
        self.assertEqual(json.loads((out/'judgment.json').read_text())['simulation']['detection'],'NOT_DETECTABLE')

    def test_same_model_label_with_different_source_is_rejected(self):
        path=self.root/'fault.json';report=json.loads(path.read_text())
        report['provenance']['files'][0]['sha256']='1'*64
        raw=json.dumps(report).encode();path.write_bytes(raw)
        self.receipt['reports']['fault']['sha256']=hashlib.sha256(raw).hexdigest();self.save()
        with self.assertRaises(ValueError):read_export(self.root)

    def test_same_scenario_label_with_different_resolved_parameters_rejected(self):
        path=self.root/'fault.json';report=json.loads(path.read_text())
        report['scenario']['values']['fixture_only']=2
        raw=json.dumps(report).encode();path.write_bytes(raw)
        self.receipt['reports']['fault']['sha256']=hashlib.sha256(raw).hexdigest();self.save()
        with self.assertRaises(ValueError):read_export(self.root)

    def test_preflight_import_needs_no_local_matlab(self):
        claim=json.loads((ROOT/'workflow/op05_unbalance_registered.json').read_text())
        args=parser().parse_args(['preflight','--claim','unused','--simulation','online-export','--native-export',str(self.root),'--literature','none'])
        self.assertTrue(preflight(args,claim)['ready'])
        self.assertFalse(preflight(args,claim)['full_acceptance_candidate'])


if __name__=='__main__':unittest.main()
