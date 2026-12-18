import copy
import json
from pathlib import Path
import sys
import subprocess
import tempfile
import unittest

import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from data import load, splits, scales, FAULTS, OPS, csv_source
from evaluate import decision, replay
from models import Interpolator, Plane, linear


class PipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg=json.loads((ROOT/'config.json').read_text())
        cls.data=load(cls.cfg,ROOT)

    def test_optimized_python_cannot_skip_integrity_checks(self):
        proc = subprocess.run(
            [sys.executable, "-B", "-O", "-c",
             "import json, pathlib, data; "
             "data.load(json.loads(pathlib.Path('config.json').read_text()), pathlib.Path('.'))"],
            cwd=ROOT, capture_output=True, text=True, timeout=60,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("Python assertions", proc.stderr)

    def test_population_and_units(self):
        d=self.data
        self.assertEqual(len(d['rows']),225)
        self.assertEqual(sum(r['fault_type']=='healthy' for r in d['rows']),27)
        self.assertTrue(all(k[2]=='m/s2' for k in d['keys'] if k[0]=='vibration'))
        self.assertFalse(any(k[0] in ('coast_down_time','oil_debris','oil_leakage') for k in d['keys']))

    def test_entire_op_and_healthy_group_isolation(self):
        folds,b=splits(self.data,self.cfg)
        self.assertFalse(b['enabled']);self.assertEqual(b['missing_L1_L2_cases'],126)
        self.assertEqual(len(folds),9)
        for fold in folds:
            sets=[set(fold[p]) for p in ('train','val','test')]
            self.assertFalse(sets[0]&sets[1] or sets[0]&sets[2] or sets[1]&sets[2])
            self.assertEqual(set.union(*sets),set(range(225)))
            for part in ('train','val','test'):
                ids={self.data['rows'][i]['case_id'] for i in fold[part]}
                self.assertTrue(all(self.data['rows'][i]['healthy_id'] in ids for i in fold[part]))

    def test_training_scale_does_not_see_test(self):
        f=splits(self.data,self.cfg)[0][0]
        a=scales(self.data,f['train']);other=dict(self.data,y=self.data['y'].copy())
        other['y'][f['test']]=1e100
        np.testing.assert_array_equal(a,scales(other,f['train']))

    def test_null_not_zero_and_physical_feature_separation(self):
        d=self.data
        for i,r in enumerate(d['rows']):
            if r['fault_type']=='damaged_seals':
                self.assertTrue(all(np.isnan(d['y'][i,j]) for j,k in enumerate(d['keys']) if k[0]=='vibration'))
        self.assertGreater(len([k for k in d['keys'] if k[0]=='vibration']),1)
        f='bearing_wear';registry=d['severity_values']
        self.assertAlmostEqual(registry[(f,1)]/registry[(f,3)],.5) # not level/3

    def test_affine_interpolation_and_explicit_extrapolation(self):
        pts=np.array([[240,1e5],[300,1e5],[240,225000],[300,225000]])
        values=2*pts[:,0]+.003*pts[:,1]
        plane=Plane(pts,values)
        for point in ([270,130000],[240,100000],[330,260000]):
            self.assertAlmostEqual(plane(point),2*point[0]+.003*point[1],places=8)
        self.assertAlmostEqual(linear([0,.5,1],[0,3,4],.75),3.5)

    def test_baseline_does_not_see_test_values(self):
        d=self.data;f=splits(d,self.cfg)[0][0]
        ids=f['train']+f['val'];p=Interpolator(d,ids)
        other=dict(d,y=d['y'].copy());other['y'][f['test']]=1e100
        p2=Interpolator(other,ids)
        np.testing.assert_allclose(p.predict(d['x'][f['test']]),p2.predict(d['x'][f['test']]),equal_nan=True)

    def test_exact_archived_decision_replay(self):
        result=replay(self.data)
        self.assertGreater(result['exact_replayed_decisions'],1000)

    def test_interval_borderline_and_three_bpfo_components(self):
        def m(name,key):
            return dict(component=name,feature_key=key,threshold_main=1.,threshold_numerical_bounds=[1.,1.],
                        delta_numerical_error=.1,component_eligible=True,component_numerical_state='PASS')
        block=dict(claim_id='PA010',measurements=[m('feature','a'),m('harmonic2','b'),m('harmonic3','c')])
        self.assertEqual(decision(block,dict(a=4.,b=3.,c=.5))['category'],'NOT_DETECTABLE')
        self.assertEqual(decision(block,dict(a=4.,b=3.,c=1.))['category'],'INCONCLUSIVE')
        self.assertEqual(decision(block,dict(a=4.,b=3.))['category'],'UNAVAILABLE')

    def test_future_B_is_level_holdout(self):
        fake=dict(self.data,rows=copy.deepcopy(self.data['rows']))
        for f in FAULTS[2:]:
            for level in (1,2):
                for op in OPS:fake['rows'].append(dict(fault_type=f,severity=level,op=op,ambient_C=25))
        folds,b=splits(fake,self.cfg);self.assertTrue(b['enabled'])
        f=folds[-1];self.assertEqual(len(f['test']),63)
        self.assertTrue(all(fake['rows'][i]['severity']==2 for i in f['test']))
        self.assertTrue(all(fake['rows'][i]['severity'] in (0,1,3) for i in f['train']+f['val']))
        self.assertTrue(all(fake['rows'][i]['fault_type']!='bearing_damage' for i in f['train']+f['val']+f['test']))

    def test_future_csv_adapter_with_real_archived_pair(self):
        import csv
        # Round-trip a real archived pair through a temporary flat CSV and its paired metadata.
        from data import SENSORS
        full=next(r for r in self.data['rows'] if r['fault_type']=='unbalance' and r['status']=='COMPLETE')
        row={k:full[k] for k in ('case_id','healthy_id','model_version','batch','experiment',
             'fault_type','op','status','severity','ambient_C','raw_features_available')}
        for name in SENSORS:
            block=full[name]
            m=block['measurements'][0]
            for key in ('claim_id','coverage','path_status','verdict','numerical_state','reason'):
                row[name+'__'+key]=block[key]
            for key in ('feature_key','unit','value_missing_reason','value','healthy_value',
                        'signed_delta','absolute_delta','delta_numerical_error'):
                row[name+'__'+key]=m[key]
        pairs={}
        for s in full:
            if not isinstance(full[s],dict) or 'measurements' not in full[s]:continue
            b=full[s];m=b['measurements'][0]
            if m.get('signed_delta') is None:continue
            pairs[b['claim_id']+':feature']=dict(delta=abs(m['signed_delta']),epsilon_delta=m['delta_numerical_error'],
                threshold_main=m['threshold_main'],threshold_numerical_bounds=m['threshold_numerical_bounds'],
                eligible=m['component_eligible'],numerical_state=m['component_numerical_state'],
                numerical_r_bounds=m['numerical_r_bounds'])
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);f=p/'sensor_responses_flat.csv';summary=p/'summary.json'
            with f.open('w',newline='') as handle:
                writer=csv.DictWriter(handle,fieldnames=list(row));writer.writeheader();writer.writerow(row)
            summary.write_text(json.dumps(dict(rows=[dict(case_id=row['case_id'],batch=row['batch'],index=1)],
                pairs={row['batch']:{'1':pairs}})))
            parsed=csv_source(f,summary)[0]
            for sensor in ('vibration','power','fluid_leakage','temperature'):
                b=parsed[sensor];m=b['measurements'][0]
                self.assertEqual(m['signed_delta'],full[sensor]['measurements'][0]['signed_delta'])
                self.assertEqual(decision(b,{m['feature_key']:m['signed_delta']})['category'],b['verdict'])


if __name__=='__main__':unittest.main()
