"""Physical and numerical cross-checks, independent of plotting."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'results'
checks=[]
def check(name,passed,value):
    checks.append({'check':name,'passed':bool(passed),'value':value})

for model in ['battery','induction_motor','pmsm','robot','gas_turbine']:
    s=json.loads((OUT/f'{model}_status.json').read_text())
    check(model+' completed',s['status']=='passed',s['status'])
    assert s['status']=='passed',s
for f in OUT.glob('*.csv'):
    d=pd.read_csv(f).select_dtypes('number')
    check(f.name+' finite',np.isfinite(d).all().all(),len(d))

for f in OUT.glob('battery_sei*.csv'):
    d=pd.read_csv(f)
    error=float(np.max(np.abs(d.capacity_Ah-5*d.time_s/3600)))
    check(f.name+' coulomb balance',error<1e-5,error)

im=pd.read_csv(OUT/'induction_motor_metrics.csv')
for _,r in im.iterrows():
    Rs=3.7*r.resistance_factor; Rr=2.1; Le=.021; Ls=.224
    ws=2*np.pi*50; wr=2*1450*2*np.pi/60
    ps,pr=np.linalg.solve(np.array([[1j*ws+Rs*(1/Ls+1/Le),-Rs/Le],
                        [-Rr/Le,1j*(ws-wr)+Rr/Le]]),[325,0])
    current=ps/Ls-(pr-ps)/Le
    exact=np.abs(current)/np.sqrt(2)
    err=abs(r.phase_a_rms_A-exact)/exact
    check(f'IM Rs factor {r.resistance_factor} phasor current',err<.005,float(err))

pm=pd.read_csv(OUT/'pmsm_metrics.csv')
for _,r in pm.iterrows():
    exact=1.5*3*.15*(1-r.flux_loss_fraction)*r.mean_iq_A
    error=abs(r.mean_torque_Nm-exact)
    check(f'PMSM loss {r.flux_loss_fraction} torque law',error<1e-6,float(error))
    check(f'PMSM loss {r.flux_loss_fraction} current regulation',abs(r.mean_iq_A-5)<.01,float(r.mean_iq_A))

robot=pd.read_csv(OUT/'robot_metrics.csv')
check('robot analytic steady velocity',robot.rms_relative_error.max()<.02,
      float(robot.rms_relative_error.max()))
gas=pd.read_csv(OUT/'gas_turbine_metrics.csv')
check('gas target thrust',np.max(np.abs(gas.net_thrust_lbf-11800))<.1,
      float(np.max(np.abs(gas.net_thrust_lbf-11800))))
check('gas shaft balance hp',np.max(np.abs(gas.shaft_net_hp))<.1,
      float(np.max(np.abs(gas.shaft_net_hp))))
(OUT/'verification.json').write_text(json.dumps(checks,indent=2))
for c in checks:
    print('PASS' if c['passed'] else 'FAIL',c['check'],c['value'])
assert all(c['passed'] for c in checks),'Verification failure'
