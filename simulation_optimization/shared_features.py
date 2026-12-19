"""Frozen absolute sensor operators. No fault/healthy ratios or evidence upgrade."""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import json, sys
from pathlib import Path
import numpy as np
from scipy.io import loadmat
from scipy.signal import resample, czt

def bandlimit(x, fs, lo, hi):
    x=np.asarray(x);f=np.fft.rfftfreq(len(x),1/fs)
    X=np.fft.rfft(x,axis=0);mask=(f>=lo)&(f<=hi)
    return np.fft.irfft(X*mask.reshape((-1,)+(1,)*(x.ndim-1)),n=len(x),axis=0)

def length_resample_1k(x, fs, duration):
    # Bandlimited Fourier series evaluated on an exact 1 ms clock.
    # The final sample is before the period endpoint, never a duplicate.
    n=len(x);K=int(np.floor(400*duration));X=np.fft.fft(x,axis=0)
    coeff=np.concatenate([X[-K:],X[:K+1]],axis=0)/n
    td=np.arange(int(np.ceil(duration*1000)))/1000
    y=czt(coeff,m=len(td),w=np.exp(2j*np.pi/(1000*duration)),a=1,axis=0)
    y*=np.exp(-2j*np.pi*K*td/duration)[:,None]
    return y.real,td

def analytic_envelope(x):
    n=len(x);h=np.zeros(n);h[0]=1
    if n%2==0:h[1:n//2]=2;h[n//2]=1
    else:h[1:(n+1)//2]=2
    return abs(np.fft.ifft(np.fft.fft(x,axis=0)*h.reshape((-1,)+(1,)*(x.ndim-1)),axis=0))

def orders(x,t,w):
    X=np.column_stack([np.ones(len(t))]+[z for k in range(1,5) for z in [np.cos(k*w*t),np.sin(k*w*t)]])
    c=np.linalg.lstsq(X,x,rcond=None)[0]
    return np.hypot(c[1::2],c[2::2])

def fit_gain_upper(t,w):
    X=np.column_stack([np.ones(len(t))]+[z for k in range(1,5) for z in [np.cos(k*w*t),np.sin(k*w*t)]])
    P=np.linalg.pinv(X);phi=2*np.pi*np.arange(256)/256;upper=[]
    for k in range(1,5):
        a,b=P[2*k-1:2*k+1]
        sampled=np.max(np.sum(abs(np.cos(phi[:,None])*a+np.sin(phi[:,None])*b),axis=1))
        upper.append(float(sampled+np.pi/256*np.sum(np.hypot(a,b))))
    return {'DC':float(np.sum(abs(P[0]))),'orders':upper,'bound_method':'support-function phase grid plus rigorous Lipschitz remainder','limit':1.42}

def envelope_peaks(x,fs,bpfo,axis=1):
    env=analytic_envelope(bandlimit(x,fs,2250,3750))
    env=env-env.mean(axis=0);n=len(env);win=.5-.5*np.cos(2*np.pi*np.arange(n)/n)
    amp=2*abs(np.fft.rfft(env*win[:,None],axis=0))/win.sum();freq=np.fft.rfftfreq(n,1/fs)
    return select_peaks(freq,amp,bpfo,axis), freq, amp

def select_peaks(freq,amp,bpfo,axis):
    out=[]
    for k in (1,2,3):
        target=k*bpfo;half=max(5,.03*target);ids=np.flatnonzero(abs(freq-target)<=half)
        p=ids[np.argmax(amp[ids,axis])]
        out.append({'harmonic':k,'theoretical_Hz':target,'peak_Hz':float(freq[p]),'peak_m_s2':float(amp[p,axis]),'search_halfwidth_Hz':half})
    return out

def observe(c,t,z,acc):
    # Drop duplicate endpoint, retain the explicitly registered full-turn period.
    duration=float(t[-1]-t[0]);t=t[:-1]-t[0];z=z[:-1];acc=acc[:-1];fs=len(t)/duration
    assert fs>=20000 and len(t)>100
    point=float(np.atleast_1d(c['structure']['bearingStations_m'])[0])
    H=np.array([[1,0,0,point],[0,1,-point,0]])
    housing=acc[:,4:8]@H.T;relative=(z[:,:4]-z[:,4:8])@H.T
    filtered=bandlimit(housing,fs,.5,10000)
    # Explicit antialias bandlimit precedes Fourier resampling, including DC.
    length=bandlimit(np.column_stack([relative,z[:,8]]),fs,0,400)
    length,td=length_resample_1k(length,fs,duration);nout=len(td)
    w=c['operating']['speed_rad_s'];p=c['bearing'][0]
    bpfo=.5*p['ballCount']*(1-p['ballDiameter_m']/p['pitchDiameter_m']*np.cos(p['contactAngle_rad']))*w/(2*np.pi)
    peaks,f,env=envelope_peaks(housing,fs,bpfo)
    peaks_x=select_peaks(f,env,bpfo,0)
    mean=length.mean(axis=0);rms=np.sqrt(np.mean((length-mean)**2,axis=0));disporder=orders(length,td,w)
    aorder=orders(filtered,t,w);arms=np.sqrt(np.mean(filtered**2,axis=0))
    features={'housing_x_ac_rms':float(arms[0]),'housing_y_ac_rms':float(arms[1]),
      'housing_y_1x_peak':float(aorder[0,1]),'housing_y_2x_peak':float(aorder[1,1]),
      'housing_x_1x_peak':float(aorder[0,0]),'housing_x_2x_peak':float(aorder[1,0]),
      'relative_y_ac_rms':float(rms[1]),'relative_x_ac_rms':float(rms[0]),
      'relative_y_1x_peak':float(disporder[0,1]),'relative_x_mean':float(mean[0]),
      'rotor_axial_mean':float(mean[2])}
    for axis,pp in [('x',peaks_x),('y',peaks)]:
        for k,peak in enumerate(pp,1):features[f'housing_{axis}_bpfo{k}_env_peak']=peak['peak_m_s2']
    zbound=z_design_bounds(features)
    return {'features':features,'BPFO_input_derived_Hz':float(bpfo),'envelope_peaks':peaks,
      'housing_order1to4_xy_peak_m_s2':aorder.tolist(),'relative_order1to4_xy_peak_m':disporder[:,:2].tolist(),
      'length_fit_gain_upper':fit_gain_upper(td,w),
      'window_s':duration,'turns':duration*w/(2*np.pi),'sample_rate_Hz':fs,'length_resample_Hz':1000.0,
      'acceleration_raw_xy_peak_m_s2':np.max(abs(housing),axis=0).tolist(),
      'relative_raw_xyz_peak_m':np.max(abs(np.column_stack([relative,z[:,8]])),axis=0).tolist(),
      'unimplemented_direction':'Z','cross_axis_applicability':'CONDITIONAL_DESIGN_ASSUMPTION',
      'z_design_bounds':zbound,'z_assumption_note':'Z向上界为设计假设，未建模验证；不对中和不平衡可能存在较大轴向振动',
      'absolute_amplitudes':True,'scientific_threshold_comparison':False,'param_source':'demo','realPumpValidated':False}

def z_design_bounds(features):
    out={}
    for name in ['ac_rms','1x_peak','2x_peak','bpfo1_env_peak','bpfo2_env_peak','bpfo3_env_peak']:
        x=abs(features['housing_x_'+name]);y=abs(features['housing_y_'+name]);z=max(x,y)
        out[name]={'Z_upper':z,'Rperp_x':y+z,'Rperp_y':x+z,'unit':'m/s2',
          'value_kind':'design_assumption','validated_aspects':[],'evidence':None,
          'reason':'Z向上界为设计假设，未建模验证','usage':'cross-axis threshold input only; not Z output'}
    return out

def compare(items):
    floor={k:(.009 if 'rms' in k else .0128) for k in items[0]['features'] if k.startswith('housing')}
    floor.update({k:.0312 for k in floor if '_env_' in k})
    floor.update({k:12.3e-6 for k in items[0]['features'] if not k.startswith('housing')})
    differences=[{k:abs(b['features'][k]-a['features'][k]) for k in floor} for a,b in zip(items[:-1],items[1:])]
    budget={k:.0125*v for k,v in floor.items()}
    return {'adjacent_differences':differences,'budget':budget,'passed':all(differences[-1][k]<=v for k,v in budget.items()),
      'criterion':'numerical error only; no health/fault effect or scientific verdict'}

if __name__=='__main__':
    p=Path(sys.argv[1]);out=Path(sys.argv[2]);assert not out.exists()
    d=loadmat(p,simplify_cells=True,variable_names=['c','t','state','acceleration'])
    r=observe(d['c'],d['t'],d['state'],d['acceleration'])
    # The Workflow CLI emits Simulator display text. Keep observe() identical
    # to the frozen benchmark reference, including its historical metadata.
    note = 'The Z-axis upper bound is an unvalidated design assumption.'
    r['z_assumption_note'] = note + ' Misalignment or unbalance may produce greater axial vibration.'
    for bound in r['z_design_bounds'].values():
        bound['reason'] = note
    out.write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')
