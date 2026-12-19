"""Actual bandlimited simulated waveforms; no synthetic macro time series."""
from pathlib import Path
import sys,json
import numpy as np
from scipy.io import loadmat
from scipy.signal import resample
from case_features import bandlimit,length_resample_1k
p=Path(sys.argv[1]);out=Path(sys.argv[2]);assert not out.exists()
d=loadmat(p,simplify_cells=True,variable_names=['c','t','state','acceleration'])
c=d['c'];T=float(d['t'][-1]-d['t'][0]);z=d['state'][:-1];acc=d['acceleration'][:-1];fs=len(z)/T
station=float(np.atleast_1d(c['structure']['bearingStations_m'])[0]);H=np.array([[1,0,0,station],[0,1,-station,0]])
xy=acc[:,4:8]@H.T;relative=(z[:,:4]-z[:,4:8])@H.T
acc_valid=np.max(abs(xy),axis=0)<50*9.80665
disp_valid=np.max(abs(np.column_stack([relative,z[:,8]])),axis=0)<.5e-3
N=int(np.ceil(T*25600));xy=resample(bandlimit(xy,fs,.5,10000),N,axis=0);ta=np.arange(N)*T/N
rel,td=length_resample_1k(bandlimit(np.column_stack([relative,z[:,8]]),fs,0,400),fs,T)
def leaf(v,u,point,valid=True):
 return dict(value=v if valid else None,unit=u,path_implemented=True,in_valid_range=bool(valid),range_reason='Bandlimited actual model trajectory; demo sensor/installation assumptions' if valid else 'Outside the registered sensor range; raw trajectory retained locally',param_source='demo',validated_aspects=['numerical_window_convergence'],evidence=['steady_formal.feature_convergence.json'],value_kind='derived_time_waveform',measurement_point=point,realPumpValidated=False)
a=dict(source='actual_simulated_formal_window',duration_s=T,raw_source=p.name,measurement_noise_added=False,
 acceleration=dict(time_s=ta.tolist(),sample_rate_Hz=N/T,x=leaf(xy[:,0].tolist(),'m/s2','6308 housing X',acc_valid[0]),y=leaf(xy[:,1].tolist(),'m/s2','6308 housing Y',acc_valid[1]),z=dict(value=None,unit='m/s2',path_implemented=False,in_valid_range=False,range_reason='Z housing motion not implemented',param_source='demo',validated_aspects=[],evidence=None)),
 displacement=dict(time_s=td.tolist(),sample_rate_Hz=1000,relative_x=leaf(rel[:,0].tolist(),'m','shaft relative to 6308 housing X',disp_valid[0]),relative_y=leaf(rel[:,1].tolist(),'m','shaft relative to 6308 housing Y',disp_valid[1]),rotor_axial=leaf(rel[:,2].tolist(),'m','rotor axial position; not housing Z acceleration',disp_valid[2])),
 z_bound_note='The Z-axis upper bound is an unvalidated design assumption. Misalignment or unbalance may produce greater axial vibration.',anti_alias='0.5–10000 Hz acceleration; 0–400 Hz position; bandlimit before resampling',formal_relation_verdict_executed=False)
out.write_text(json.dumps(a,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n')
