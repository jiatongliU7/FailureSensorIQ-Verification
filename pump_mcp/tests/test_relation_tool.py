import copy
import csv
import json
import tempfile
from pathlib import Path
import shutil
import unittest

from jsonschema import Draft202012Validator, ValidationError
from pump_mcp.lookup import Archive, ROOT, output_validator


class RelationToolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.archive=Archive()
        cls.validator=output_validator('relation')

    def test_all_80_relations_are_exact_and_schema_valid(self):
        self.assertEqual(len(self.archive.relations),80)
        for row in self.archive.relations:
            got=self.archive.call('get_relation_verdict',dict(fault=row['fault'],sensor=row['sensor']))
            self.assertEqual(got,row)
            self.validator.validate(got)
        with (ROOT/'data/relation_results.csv').open(encoding='utf-8-sig') as f:
            rows=list(csv.DictReader(f))
        self.assertEqual(len(rows),80)
        self.assertEqual({r['claim_id'] for r in rows},{r['claim_id'] for r in self.archive.relations})

    def test_changed_verdict_retains_old_scope_and_real_ranges(self):
        row=self.archive.call('get_relation_verdict',dict(fault='damaged impeller',sensor='pressure or vacuum'))
        self.assertEqual(row['claim_id'],'PA027')
        self.assertEqual(row['simulation_conclusion'],'CONDITIONAL_SUPPORT')
        self.assertEqual(row['old_simulation_conclusion'],'NOT_DETECTABLE')
        self.assertEqual(row['supported_operating_points'],['OP06','OP08','OP09'])
        self.assertTrue(row['is_post_hoc'])
        self.assertEqual(row['severity'],3)
        self.assertEqual(row['ambient_C'],25)
        details=row['detectable_condition_details']
        self.assertEqual(row['detectable_speed_rpm_min'],min(d['actual_fault_rpm'] for d in details))
        self.assertEqual(row['detectable_flow_m3_h_max'],max(d['fault_flow_m3_h'] for d in details))
        row['supported_operating_points'].clear()
        self.assertEqual(len(self.archive.call('get_relation_verdict',dict(fault='damaged impeller',sensor='pressure or vacuum'))['supported_operating_points']),3)

    def test_unmodeled_and_incomplete_environment_are_not_negative_evidence(self):
        for args in [dict(fault='unbalance',sensor='oil debris'),dict(fault='bearing damage',sensor='temperature')]:
            row=self.archive.call('get_relation_verdict',args)
            self.assertEqual(row['simulation_conclusion'],'INCONCLUSIVE')
            self.assertEqual(row['dataset_agreement'],'INCONCLUSIVE')
        oil=self.archive.call('get_relation_verdict',dict(fault='unbalance',sensor='oil debris'))
        self.assertIsNone(oil['r_min'])
        self.assertIsNone(oil['detectable_speed_rpm_min'])
        temp=self.archive.call('get_relation_verdict',dict(fault='bearing damage',sensor='temperature'))
        self.assertEqual(temp['environment_status'],'INCOMPLETE')
        self.assertEqual(len(temp['environment_missing_or_uncertain']),18)

    def test_inputs_do_not_allow_compute_or_version_substitution(self):
        query=dict(fault='unbalance',sensor='vibration')
        for args in [{**query,'model_version':'V9-B'},{**query,'sensor':'arbitrary'},{**query,'run':True},
                     {**query,'fault':'damaged_impeller'}]:
            with self.assertRaises(ValidationError):self.archive.call('get_relation_verdict',args)

    def test_225_completed_steady_responses_available_without_filling_absent_outputs(self):
        steady=[r for r in self.archive.rows if r['experiment']=='steady' and r['status']=='COMPLETE']
        self.assertEqual(len(steady),225)
        self.assertTrue(all(r['raw_features_available'] for r in steady))
        for r in self.archive.rows:
            for s in ('oil_debris','oil_leakage'):
                self.assertTrue(all(m['value'] is None for m in r[s]['measurements']))
        self.assertEqual(sum(r['status']=='CANCELLED' for r in self.archive.rows),18)

    def test_duplicate_relation_identity_is_rejected_without_a_manifest(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);(root/'data').mkdir();(root/'docs').mkdir()
            for filename in ('tools.json','docs/output.schema.json','data/sensor_responses.parquet'):
                shutil.copyfile(ROOT/filename,root/filename)
            rows=copy.deepcopy(self.archive.relations)
            rows[-1]=copy.deepcopy(rows[0])
            (root/'data/relation_results.json').write_text(json.dumps(rows))
            with self.assertRaisesRegex(ValueError,'Invalid relation identity'):
                Archive(root)


if __name__=='__main__':unittest.main()
