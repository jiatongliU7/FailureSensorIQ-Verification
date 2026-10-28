"""Five asset-class feasibility experiments; native upstream physics, local wrappers.
Run from project root: .venv/bin/python scripts/run_models.py [model ...]
"""
import os
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault('PYBAMM_DISABLE_TELEMETRY', 'true')
os.environ.setdefault('OPENMDAO_REPORTS', '0')
os.environ.setdefault('MPLCONFIGDIR', str(ROOT / '.mplconfig'))
os.environ.setdefault('XDG_CACHE_HOME', str(ROOT / '.cache'))
import sys, json, time, traceback, platform
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.integrate import solve_ivp
from importlib.metadata import version

OUT = ROOT / 'results'
OUT.mkdir(exist_ok=True)

def save(name, cases, metrics, x, y, xlabel, ylabel):
    fig, ax = plt.subplots(figsize=(8, 4.5), layout='constrained')
    for label, df in cases:
        assert np.isfinite(df.select_dtypes('number').to_numpy()).all(), label
        df.to_csv(OUT / f'{name}_{label}.csv', index=False)
        ax.plot(df[x], df[y], label=label)
    ax.set(xlabel=xlabel, ylabel=ylabel, title=name.replace('_', ' ').title())
    ax.legend(); ax.grid(alpha=.25)
    fig.savefig(OUT / f'{name}.png', dpi=170); plt.close(fig)
    pd.DataFrame(metrics).to_csv(OUT / f'{name}_metrics.csv', index=False)
    return metrics

def battery():
    import pybamm
    cases, metrics = [], []
    for factor in [1, 10, 50]:
        start = time.perf_counter()
        model = pybamm.lithium_ion.SPMe({'SEI': 'solvent-diffusion limited'})
        par = pybamm.ParameterValues('OKane2022')
        par.update({'Initial SEI thickness [m]': par['Initial SEI thickness [m]'] * factor,
                    'Current function [A]': 5.0})
        sol = pybamm.Simulation(model, parameter_values=par).solve(np.linspace(0, 3600, 361))
        t = np.linspace(0, float(sol.t[-1]), 361)
        df = pd.DataFrame({'time_s':t, 'voltage_V':sol['Terminal voltage [V]'](t),
                           'capacity_Ah':sol['Discharge capacity [A.h]'](t)})
        cases.append((f'sei_x{factor}',df))
        metrics.append({'sei_factor':factor, 'initial_sei_m':par['Initial SEI thickness [m]'],
                        'end_time_s':t[-1], 'capacity_Ah':df.capacity_Ah.iloc[-1],
                        'voltage_at_1800s_V':float(sol['Terminal voltage [V]'](1800)),
                        'termination':str(sol.termination), 'wall_s':time.perf_counter()-start})
    return save('battery', cases, metrics, 'time_s','voltage_V','Time (s)','Terminal voltage (V)')

def induction_motor():
    from motulator.drive.model import InductionMachine
    from motulator.drive.model import InductionMachinePars
    cases, metrics = [], []
    for factor in [1, 1.5, 2]:
        start = time.perf_counter()
        machine = InductionMachine(InductionMachinePars(n_p=2, R_s=3.7*factor,
            R_r=2.1, L_ell=.021, L_s=.224))
        machine.inp.w_M = 1450*2*np.pi/60
        def rhs(t, z):
            machine.state.psi_s_ab, machine.state.psi_r_ab = z
            machine.inp.u_s_ab = 325*np.exp(1j*2*np.pi*50*t)
            machine.set_outputs(t)
            return machine.rhs(t)
        t = np.linspace(0, 2, 10001)
        sol = solve_ivp(rhs, [0,2], np.zeros(2,dtype=complex), t_eval=t,
                        rtol=1e-7, atol=1e-9, max_step=2e-4)
        assert sol.success, sol.message
        current, torque = [], []
        for ti, z in zip(t,sol.y.T):
            rhs(ti,z); current.append(machine.out.i_s_ab); torque.append(machine.out.tau_M)
        current = np.array(current); torque=np.array(torque); mask=t>=1.5
        rms = np.sqrt(np.mean(current[mask].real**2))
        df=pd.DataFrame({'time_s':t,'phase_a_A':current.real,'torque_Nm':torque})
        cases.append((f'Rs_x{factor:g}',df))
        metrics.append({'resistance_factor':factor,'phase_a_rms_A':rms,
            'mean_torque_Nm':np.mean(torque[mask]),'stator_copper_loss_W':3*3.7*factor*rms**2,
            'wall_s':time.perf_counter()-start})
    return save('induction_motor',cases,metrics,'time_s','torque_Nm','Time (s)','Torque (N m)')

def pmsm():
    from motulator.drive.model import SynchronousMachine
    from motulator.drive.model import SynchronousMachinePars
    cases, metrics = [], []
    for loss in [0,.15,.30]:
        start=time.perf_counter()
        machine=SynchronousMachine(SynchronousMachinePars(n_p=3,R_s=.5,L_d=.005,L_q=.005,
                                                          psi_f=.15*(1-loss)))
        machine.inp.w_M=100
        def rhs(t,z):
            machine.state.psi_s_dq=z[0]
            machine.state.theta_m=300*t+0j
            machine.set_outputs(t)
            err=5j-machine.out.i_s_dq
            u=.5*machine.out.i_s_dq + 1j*300*machine.state.psi_s_dq + 15*err + z[1]
            machine.inp.u_s_ab=u*np.exp(1j*300*t)
            machine.set_outputs(t)
            return [machine.rhs(t)[0], 1000*err]
        t=np.linspace(0,.5,2501)
        sol=solve_ivp(rhs,[0,.5],np.array([machine.par.psi_f+0j,0j]),t_eval=t,
                      rtol=1e-8,atol=1e-10,max_step=2e-4)
        assert sol.success,sol.message
        iq,torque=[],[]
        for ti,z in zip(t,sol.y.T):
            rhs(ti,z); iq.append(machine.out.i_s_dq.imag); torque.append(machine.out.tau_M)
        iq=np.array(iq); torque=np.array(torque); mask=t>=.4
        cases.append((f'flux_loss_{loss:.0%}',pd.DataFrame({'time_s':t,'iq_A':iq,'torque_Nm':torque})))
        metrics.append({'flux_loss_fraction':loss,'mean_iq_A':np.mean(iq[mask]),
                        'mean_torque_Nm':np.mean(torque[mask]),'wall_s':time.perf_counter()-start})
    return save('pmsm',cases,metrics,'time_s','torque_Nm','Time (s)','Torque (N m)')

def robot():
    import mujoco
    cases,metrics=[],[]
    # Local one-link robot, reusing MuJoCo rigid-body dynamics, not a fitted robot twin.
    xml = """<mujoco model="single_link_actuator">
      <option timestep="0.001" gravity="0 0 0" integrator="implicitfast"/>
      <worldbody><body name="link"><joint name="hinge" type="hinge" axis="0 0 1"/>
      <geom type="capsule" fromto="0 0 0 0.5 0 0" size="0.04" mass="2"/>
      </body></worldbody><actuator><motor joint="hinge" gear="1"/></actuator>
    </mujoco>"""
    (ROOT/'provenance'/'robot.xml').write_text(xml)
    for damping in [.1,1,3]:
        start=time.perf_counter()
        model=mujoco.MjModel.from_xml_string(xml)
        model.dof_damping[0]=damping
        data=mujoco.MjData(model)
        rows=[]
        for i in range(10000):
            t=data.time; tau=np.sin(2*np.pi*.5*t)
            data.ctrl[0]=tau
            mujoco.mj_step(model,data)
            rows.append((data.time,data.qpos[0],data.qvel[0],tau))
        df=pd.DataFrame(rows,columns=['time_s','q_rad','velocity_rad_s','input_torque_Nm'])
        mask=df.time_s>=5
        # Analytic linear reference J*qdd+b*qd=tau for this free hinge.
        mujoco.mj_forward(model,data)
        inertia=float(model.dof_M0[0])
        omega=np.pi
        analytic_rms=1/np.sqrt(2*(damping**2+(inertia*omega)**2))
        rms=np.sqrt(np.mean(df.loc[mask,'velocity_rad_s']**2))
        metrics.append({'damping_Nm_s_rad':damping,'inertia_kg_m2':inertia,
            'velocity_rms_rad_s':rms,'analytic_steady_rms_rad_s':analytic_rms,
            'rms_relative_error':abs(rms-analytic_rms)/analytic_rms,
            'wall_s':time.perf_counter()-start})
        cases.append((f'damping_{damping:g}',df))
    return save('robot',cases,metrics,'time_s','velocity_rad_s','Time (s)','Joint velocity (rad/s)')

def gas_turbine():
    import openmdao.api as om
    sys.path.insert(0,str(ROOT/'provenance'))
    from simple_turbojet import Turbojet
    cases,metrics=[],[]
    for loss in [0,.05,.10]:
        start=time.perf_counter()
        prob=om.Problem(model=Turbojet(),reports=False)
        prob.model.set_input_defaults('Nmech',8070,units='rpm')
        for component,mach in [('inlet',.6),('comp',.02),('burner',.02),('turb',.4)]:
            prob.model.set_input_defaults(component+'.MN',mach)
        prob.setup()
        for key,val in {'fc.alt':0,'fc.MN':1e-6,'balance.Fn_target':11800,
            'balance.T4_target':2370,'comp.PR':13.5,'comp.eff':.83*(1-loss),
            'turb.eff':.86,'burner.dPqP':.03,'nozz.Cv':.99,'balance.FAR':.01755,
            'balance.W':168.453,'balance.turb_PR':4.461,
            'fc.balance.Pt':14.6955,'fc.balance.Tt':518.665}.items():
            prob.set_val(key,val)
        prob.model.nonlinear_solver.options['err_on_non_converge']=True
        prob.set_solver_print(level=-1); prob.run_model()
        get=lambda key:float(prob.get_val(key).item())
        m={'compressor_eff_loss_fraction':loss,'compressor_efficiency':.83*(1-loss),
           'compressor_exit_T_K':float(prob.get_val('comp.Fl_O:tot:T',units='K').item()),
           'fuel_flow_lbm_s':get('burner.Wfuel'),'TSFC_lbm_lbf_h':get('perf.TSFC'),
           'net_thrust_lbf':get('perf.Fn'),'mass_flow_lbm_s':get('balance.W'),
           'shaft_net_hp':get('shaft.pwr_net'),'wall_s':time.perf_counter()-start}
        assert abs(m['net_thrust_lbf']-11800)<.1
        assert abs(m['shaft_net_hp'])<.1
        metrics.append(m); prob.cleanup()
    df=pd.DataFrame(metrics)
    return save('gas_turbine',[('design_sweep',df)],metrics,'compressor_eff_loss_fraction',
                'compressor_exit_T_K','Compressor efficiency loss fraction','Compressor exit temperature (K)')

MODELS={'battery':battery,'induction_motor':induction_motor,'pmsm':pmsm,'robot':robot,'gas_turbine':gas_turbine}
if __name__=='__main__':
    status={}
    for name in (sys.argv[1:] or MODELS):
        print('RUN',name,flush=True)
        try:
            status[name]={'status':'passed','metrics':MODELS[name]()}
            print('PASS',name,flush=True)
        except Exception:
            status[name]={'status':'failed','error':traceback.format_exc()}
            print(status[name]['error'],flush=True)
        (OUT/f'{name}_status.json').write_text(json.dumps(status[name],indent=2))
    (OUT/'environment.json').write_text(json.dumps({'python':platform.python_version(),
        'platform':platform.platform(),'versions':{p:version(p) for p in
        ['pybamm','motulator','mujoco','om-pycycle','openmdao','numpy','scipy']}},indent=2))
    if any(s['status']=='failed' for s in status.values()): sys.exit(1)
