import unittest,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src/python'))
from case_features import bandlimit,analytic_envelope,orders,envelope_peaks,compare,length_resample_1k,fit_gain_upper
class Conversion(unittest.TestCase):
 def test_band_antialias(self):
  fs=32768;t=np.arange(fs)/fs;x=3+np.cos(2*np.pi*100*t)+10*np.cos(2*np.pi*700*t)
  self.assertLess(np.max(abs(bandlimit(x,fs,0,400)-(3+np.cos(2*np.pi*100*t)))),1e-11)
 def test_rms_orders(self):
  t=np.arange(5000)/1000;x=4+3*np.cos(2*np.pi*46*t)+2*np.sin(4*np.pi*46*t)
  a=orders(x,t,2*np.pi*46);self.assertTrue(np.allclose(a,[3,2,0,0],atol=1e-12))
  self.assertAlmostEqual(float(np.sqrt(np.mean(bandlimit(x,1000,.5,10000)**2))),np.sqrt(6.5),places=12)
 def test_absolute_envelope_family(self):
  fs=32768;t=np.arange(fs*5)/fs;mod=10+sum(a*np.cos(2*np.pi*k*140*t) for k,a in enumerate([2,1,.5],1))
  x=mod*np.cos(2*np.pi*3000*t);p,_,_=envelope_peaks(np.column_stack([x,x]),fs,140)
  self.assertTrue(np.allclose([v['peak_Hz'] for v in p],[140,280,420]))
  self.assertTrue(np.allclose([v['peak_m_s2'] for v in p],[2,1,.5],atol=1e-10))
 def test_exact_millisecond_clock(self):
  T=5.013;n=170001;t=np.arange(n)*T/n;z=np.column_stack([3+np.cos(2*np.pi*211*t/T),2+np.sin(2*np.pi*50*t/T)])
  y,td=length_resample_1k(z,n/T,T)
  self.assertLess(np.max(abs(np.diff(td)-.001)),1e-15)
  target=np.column_stack([3+np.cos(2*np.pi*211*td/T),2+np.sin(2*np.pi*50*td/T)])
  self.assertLess(np.max(abs(y-target)),1e-8)
 def test_fit_gain(self):
  t=np.arange(5013)/1000;g=fit_gain_upper(t,2*np.pi*211/5.013)
  self.assertTrue(all(x<1.42 for x in [g['DC']]+g['orders']))
 def test_budget_is_not_frequency_validation(self):
  r=compare([{'features':{'relative_x_mean':1e-5}},{'features':{'relative_x_mean':2e-5}}]);self.assertFalse(r['passed'])
if __name__=='__main__':unittest.main()
