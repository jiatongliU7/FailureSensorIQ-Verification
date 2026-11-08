import unittest,sys,tempfile,subprocess,json
from pathlib import Path
import numpy as np
from scipy.io import savemat
SRC=Path(__file__).resolve().parents[1]/'src/python';sys.path.insert(0,str(SRC))
from case_features import z_design_bounds
class SteadyWaveforms(unittest.TestCase):
 def test_same_feature_z_bound(self):
  suffix=['ac_rms','1x_peak','2x_peak','bpfo1_env_peak','bpfo2_env_peak','bpfo3_env_peak'];f={}
  for i,k in enumerate(suffix):f['housing_x_'+k]=i+3;f['housing_y_'+k]=i+4
  a=z_design_bounds(f)
  for i,k in enumerate(suffix):
   self.assertEqual(a[k]['Z_upper'],i+4);self.assertEqual(a[k]['Rperp_x'],2*i+8);self.assertEqual(a[k]['Rperp_y'],2*i+7)
   self.assertEqual(a[k]['validated_aspects'],[]);self.assertIsNone(a[k]['evidence'])
 def test_waveform_matches_actual_synthetic_samples(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td);fs=32768;t=np.arange(fs+1)/fs;z=np.zeros((len(t),20));acc=np.zeros((len(t),9));acc[:,4]=2*np.cos(2*np.pi*120*t)+3*np.cos(2*np.pi*14000*t);acc[:,5]=np.sin(2*np.pi*80*t);z[:,0]=1e-5*np.cos(2*np.pi*50*t);z[:,8]=2e-5
   savemat(p/'a.mat',dict(c=dict(structure=dict(bearingStations_m=[0.,1.])),t=t,state=z,acceleration=acc))
   subprocess.run([sys.executable,str(SRC/'case_waveforms.py'),str(p/'a.mat'),str(p/'a.json')],check=True)
   a=json.loads((p/'a.json').read_text());ta=np.array(a['acceleration']['time_s']);x=np.array(a['acceleration']['x']['value'])
   self.assertLess(np.max(abs(x-2*np.cos(2*np.pi*120*ta))),1e-9);self.assertIsNone(a['acceleration']['z']['value'])
   self.assertEqual(a['acceleration']['sample_rate_Hz'],25600);self.assertEqual(len(a['displacement']['time_s']),1000)
   self.assertTrue(np.allclose(a['displacement']['rotor_axial']['value'],2e-5));self.assertFalse(a['measurement_noise_added'])
   acc[:,4]*=1000;savemat(p/'b.mat',dict(c=dict(structure=dict(bearingStations_m=[0.,1.])),t=t,state=z,acceleration=acc))
   subprocess.run([sys.executable,str(SRC/'case_waveforms.py'),str(p/'b.mat'),str(p/'b.json')],check=True)
   b=json.loads((p/'b.json').read_text());self.assertIsNone(b['acceleration']['x']['value']);self.assertFalse(b['acceleration']['x']['in_valid_range'])
if __name__=='__main__':unittest.main()
