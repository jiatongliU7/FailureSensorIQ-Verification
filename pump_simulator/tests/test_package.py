"""Portable package checks. Standard library only; no simulation or selection on real data."""
from pathlib import Path
import csv,hashlib,importlib.util,json,unittest
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
BASE=ROOT/'protocol/V8-S1-v1.3';NEW=ROOT/'protocol/V8-S1-v1.4-TIME'
spec=importlib.util.spec_from_file_location('design',BASE/'tools/design_reference.py')
ref=importlib.util.module_from_spec(spec);spec.loader.exec_module(ref)
PARAMS=read(BASE/'sensitivity_registry.json')['parameters']

class Package(unittest.TestCase):
    def test_three_complete_frozen_sets(self):
        self.assertEqual({p.name for p in (ROOT/'protocol').iterdir()}, {'V8-S1-v1.0','V8-S1-v1.3','V8-S1-v1.4-TIME'})
        for folder in (ROOT/'protocol').iterdir():
            for line in (folder/'SHA256SUMS').read_text().splitlines():
                h,n=line.split('  ',1);self.assertEqual(sha(folder/n),h,n)
    def test_full_manifest(self):
        listed=set()
        for line in (ROOT/'SHA256SUMS').read_text().splitlines():
            h,n=line.split('  ',1);self.assertEqual(sha(ROOT/n),h,n);listed.add(n)
        actual={str(p.relative_to(ROOT)) for p in ROOT.rglob('*') if p.is_file() and p.relative_to(ROOT).parts[0]!='results' and not {'.git','__pycache__'}.intersection(p.relative_to(ROOT).parts)}
        self.assertEqual(actual,listed|{'SHA256SUMS'})
    def test_inventory(self):
        with (ROOT/'FILES.csv').open(newline='') as f:rows=list(csv.DictReader(f))
        for r in rows:self.assertEqual((ROOT/r['path']).stat().st_size,int(r['bytes']));self.assertEqual(sha(ROOT/r['path']),r['sha256'])
    def test_small_file_budget(self):
        files=[p for p in ROOT.rglob('*') if p.is_file() and p.relative_to(ROOT).parts[0]!='results' and not {'.git','__pycache__'}.intersection(p.relative_to(ROOT).parts)]
        self.assertLess(len(files),350)
    def test_only_final_runtime_directories(self):
        names={p.name for p in ROOT.iterdir() if p.is_dir() and p.name not in {'.git','__pycache__','results'}}
        self.assertEqual(names,{'src','config','tests','examples','reports','protocol'})
    def test_four_reports(self):self.assertEqual({p.stem for p in (ROOT/'reports').iterdir()},{'STEP1','STEP2','STEP3','COAST'})
    def test_no_runtime_local_paths(self):
        for p in (ROOT/'src').rglob('*'):
            if p.suffix in {'.m','.py'}:
                s=p.read_text();self.assertNotIn('/Users/',s);self.assertNotIn('/opt/anaconda3',s)
                self.assertNotIn('v8/step3/',s);self.assertNotIn('outputs/V8_',s)
    def test_unique_functions(self):
        names=[p.name for p in (ROOT/'src').rglob('*.m')];self.assertEqual(len(names),len(set(names)))
    def test_minimal_initials(self):self.assertEqual(len(list((ROOT/'config/healthy_seeds').glob('*.mat'))),9)
    def test_no_screening_selection(self):
        p=read(NEW/'protocol.json');self.assertIsNone(p['selected_parameter_ids']);self.assertEqual(p['status'],'REGISTERED_NOT_RUN')
    def test_ranges_unchanged(self):self.assertEqual((NEW/'sensitivity_registry.json').read_bytes(),(BASE/'sensitivity_registry.json').read_bytes())
    def test_time_cells(self):
        c=read(NEW/'TIME_CELLS.json');self.assertEqual(len(c),8)
        self.assertEqual(sum(x['physical_result']=='NO_MODELED_PATH' for x in c),6)
        self.assertTrue(all(x['scientific_verdict']=='INCONCLUSIVE' for x in c))
    def test_pb_orthogonal(self):
        m=ref.pb44()
        for j in range(40):
            self.assertEqual(sum(r[j] for r in m),0)
            for k in range(j):self.assertEqual(sum(r[j]*r[k] for r in m),0)
    def test_time_oa(self):
        a=ref.shared_interval(PARAMS,[p['id'] for p in PARAMS[:3]])
        self.assertEqual((a['size'],len(a['rows']),a['unique_configurations']),(16,17,9))
    def test_failure_isolation(self):
        s=ref.screening_scenarios(PARAMS);r=ref.select_top_three(PARAMS,s,{'PA021':[1]*44+[None]},['PA021'])
        self.assertEqual(r['status'],'SCREENING_NOT_READY')
        lock=ref.lock_union(PARAMS,{'TIME':r},['TIME']);q=ref.eligible_interval('TIME',lock,[2]*17,16);self.assertIsNone(q['r_lo'])
    def test_interval_incomplete(self):
        q=ref.complete_interval([1]*16+[None],16);self.assertIsNone(q['r_lo'])
    def test_threshold_strict(self):
        self.assertEqual(ref.case_category(1,2),'INCONCLUSIVE');self.assertEqual(ref.case_category(.2,1),'INCONCLUSIVE')
    def test_examples_are_healthy(self):
        for p in (ROOT/'examples').glob('*.json'):
            q=read(p);
            if q['schema_version']=='2.0':self.assertEqual((q['family'],q['level']),('healthy',0))
            else:
                self.assertEqual((q['schema_version'],q['operation']),('3.0','case'))
                self.assertIn((q['fault_type'],q['severity']),[('healthy',0),('unbalance',1)])

if __name__=='__main__':unittest.main(verbosity=2)
