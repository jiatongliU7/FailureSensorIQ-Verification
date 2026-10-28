"""Build five individual Markdown reports and a self-contained HTML report."""
from pathlib import Path
import base64, datetime, hashlib, html, json
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'results'; REPORT=ROOT/'reports'
REPORT.mkdir(exist_ok=True)
INFO={
'battery':{
'title':'Lithium-ion battery — SEI film growth sensitivity',
'source':'https://github.com/pybamm-team/PyBaMM',
'reuse':'Native PyBaMM Single Particle Model with electrolyte (SPMe), solvent-diffusion-limited SEI submodel, and built-in OKane2022 parameters. The local wrapper changes initial SEI film thickness and runs a discharge.',
'physics':'The electrochemical model resolves particle diffusion, electrolyte transport and electrode potentials. The SEI submodel adds a film overpotential and consumes lithium through side reactions. Here initial film thickness is the intervention; it is not inferred from a measured aged cell.',
'protocol':'Three initial SEI thickness multipliers: 1× baseline, 10× and 50×. All use 5 A constant discharge, identical remaining built-in parameters, and at most 3,600 s simulation time. Each run stops at its voltage event if encountered earlier. Curves are resampled to 361 points within each solution interval. Baseline means the model reference condition, not zero SEI.',
'claim':'Under the specified discharge conditions, increasing initial SEI film thickness lowers terminal voltage at 1,800 s.',
'limitations':'Thickness factors are sensitivity settings, not calibrated aging stages. Changing film thickness alone does not reconstruct the lithium inventory and cycling history of a real aged cell. This run does not validate long-term capacity fade, plating, particle cracking or thermal runaway. Capacity here means discharged charge up to the simulated endpoint, not independently measured full-cell capacity.',
'feasibility':'Recommended first integration candidate for voltage/current claims with explicit chemistry, SOC and operating conditions. Add cycling, temperature/load sweeps and independent cell validation before claiming degradation prognosis.'},
'induction_motor':{
'title':'Induction motor — stator resistance degradation proxy',
'source':'https://github.com/Aalto-Electric-Drives/motulator',
'reuse':'Native motulator InductionMachine and InductionMachinePars. SciPy integrates the upstream electrical state derivatives. Local code supplies voltage and externally imposed shaft speed; it does not reimplement the machine equations.',
'physics':'The symmetric Γ-equivalent circuit evolves complex stator and rotor flux linkages. Stator and rotor resistances, main and leakage inductances determine current and electromagnetic torque. A higher stator resistance is a lumped thermal/electrical parameter change, not a geometrically resolved winding defect.',
'protocol':'Stator resistance 3.7, 5.55 and 7.4 Ω; rotor resistance 2.1 Ω; main inductance 0.224 H; leakage inductance 0.021 H; two pole pairs. Balanced 50 Hz voltage space vector of peak magnitude 325 V, imposed shaft speed 1,450 rpm. Simulate 2 s from zero flux; evaluate the final 0.5 s. The prime mover/dynamometer holding speed is implicit.',
'claim':'At the specified fixed voltage, frequency and shaft speed, increased stator resistance lowers mean electromagnetic torque.',
'limitations':'No shaft acceleration, temperature feedback, winding asymmetry, rotor-bar geometry or fault-generated negative-sequence current is simulated. This experiment cannot verify broken-rotor-bar sidebands, inter-turn short circuits, eccentricity or bearing vibration. RMS is phase-A RMS; the quoted copper loss is 3 Rs Irms².',
'feasibility':'Usable immediately for symmetric parameter-sensitivity claims. The project’s specific broken-bar and short-circuit claims require an asymmetric winding/coupled-circuit extension or another simulator.'},
'pmsm':{
'title':'Permanent-magnet synchronous motor — uniform demagnetization',
'source':'https://github.com/Aalto-Electric-Drives/motulator',
'reuse':'Native motulator SynchronousMachine and SynchronousMachinePars with a local ideal current-control wrapper.',
'physics':'The rotor-frame flux model computes d/q currents and electromagnetic torque. With equal d/q inductances, reluctance torque vanishes and torque is proportional to permanent-magnet flux times q-axis current: τ = 1.5 p ψf iq. Uniform demagnetization is represented by reducing ψf.',
'protocol':'Three pole pairs, Rs = 0.5 Ω, Ld = Lq = 5 mH, reference magnet flux linkage 0.15 Wb. Flux reductions 0%, 15% and 30%; externally imposed mechanical speed 100 rad/s. The ideal PI current loop commands id = 0 A and iq = 5 A, with state-based voltage compensation and no inverter voltage/current saturation. Simulate 0.5 s; evaluate 0.4–0.5 s.',
'claim':'At regulated q-axis current, uniform magnet-flux loss reduces mean torque in the same proportion.',
'limitations':'The controller has ideal model-state feedback. This validates an operating-condition-dependent constitutive trend, not a diagnostic algorithm. Local demagnetization, inter-turn faults, negative-sequence current, switching harmonics and torque-ripple fault signatures are outside this symmetric model. Imposed speed excludes mechanical speed-drop predictions.',
'feasibility':'Recommended for a narrow uniform-flux-loss versus torque claim. Requires richer magnetic/spatial or winding models for localized faults and harmonic diagnosis.'},
'robot':{
'title':'Robot actuator — increased joint viscous damping',
'source':'https://github.com/google-deepmind/mujoco',
'reuse':'MuJoCo native rigid-body dynamics engine. A local MJCF file defines a single rigid link and revolute actuator; this is engine reuse with a new minimal plant, not a reused validated industrial robot.',
'physics':'For the free, gravity-free hinge, J q̈ + b q̇ = τ. Viscous damping opposes joint velocity. The rigid-body inertia is computed by MuJoCo from a 2 kg capsule extending 0.5 m from the pivot, with 0.04 m radius.',
'protocol':'Damping coefficients 0.1, 1 and 3 N m s/rad. Apply a 1 N m amplitude, 0.5 Hz sinusoidal motor torque. Simulate 10 s at a 1 ms timestep with implicitfast integration; evaluate velocity RMS over 5–10 s. Gravity, contact, joint limits and feedback control are absent. Compare with the analytical steady-state RMS = 1 / sqrt(2[b² + (Jω)²]).',
'claim':'Under fixed sinusoidal torque excitation, higher viscous joint damping reduces joint-velocity RMS.',
'limitations':'A one-link actuator is a feasibility plant, not a calibrated multi-axis manipulator. No backlash, Coulomb friction, sensor faults, collisions or ROS communications are included. Reduced speed is conditional on fixed applied torque; a real closed-loop controller could instead raise motor effort.',
'feasibility':'Fast deterministic candidate for damping and actuator-response claims; next reuse a real robot model, add realistic control and validate friction parameters. PyBullet was attempted but could not compile because the local Xcode C++ toolchain was unavailable; MuJoCo wheel installation succeeded.'},
'gas_turbine':{
'title':'Gas turbine / turbojet — compressor efficiency sensitivity',
'source':'https://github.com/OpenMDAO/pyCycle/blob/4.4.0/example_cycles/simple_turbojet.py',
'reuse':'Unmodified pyCycle 4.4.0 official simple_turbojet.py, imported locally. The wrapper instantiates its Turbojet design model with OpenMDAO; the official multipoint off-design class is not run.',
'physics':'A component-based thermodynamic cycle couples flight conditions, inlet, compressor, combustor, turbine, nozzle and shaft. Nonlinear balances match target thrust, turbine-inlet temperature and net shaft power. Compressor efficiency changes compression temperature and required turbine work.',
'protocol':'Sea-level altitude, Mach 10⁻⁶, compressor pressure ratio 13.5, reference compressor efficiency 0.83, turbine efficiency 0.86, target thrust 11,800 lbf and turbine-inlet temperature 2,370 °R. Relative compressor-efficiency reductions 0%, 5% and 10%. The design solve is repeated independently at each efficiency, so mass flow and implied sizing may change. Newton nonconvergence raises an error; target thrust and shaft balance are checked.',
'claim':'At fixed design pressure ratio and the stated cycle constraints, lower compressor efficiency increases compressor outlet temperature.',
'limitations':'This is a design-point sensitivity scan, not a fixed-geometry fault trajectory, matched off-design degradation experiment, C-MAPSS run or turbofan simulation. Re-solving the design can alter flow sizing. Do not infer field thrust loss, fuel-use growth or RUL directly. No compressor fouling law, erosion kinetics or sensor faults are implemented.',
'feasibility':'Installation and coupled thermodynamic solve are feasible. Conditional candidate: first establish a healthy fixed design, freeze geometry/map scales, and inject efficiency/flow-capacity changes in off-design mode before using this as engine fault verification.'}}

def mdtable(df):
    cols=list(df.columns)
    rows=['| '+' | '.join(cols)+' |','| '+' | '.join(['---']*len(cols))+' |']
    for row in df.itertuples(index=False,name=None):
        rows.append('| '+' | '.join(f'{x:.6g}' if isinstance(x,float) else str(x) for x in row)+' |')
    return '\n'.join(rows)

def observed(name,df):
    if name=='battery':
        v=df.voltage_at_1800s_V.to_numpy(); ok=bool((v[1:]<v[:-1]).all())
        s=f'Voltage at 1,800 s: {v[0]:.5f}, {v[1]:.5f}, {v[2]:.5f} V. Baseline-to-largest-intervention change: {v[-1]-v[0]:.5f} V.'
    elif name=='induction_motor':
        v=df.mean_torque_Nm.to_numpy(); ok=bool((v[1:]<v[:-1]).all())
        s=f'Mean torque: {v[0]:.5f}, {v[1]:.5f}, {v[2]:.5f} N m. Largest-intervention change: {(v[-1]/v[0]-1)*100:.2f}%.'
    elif name=='pmsm':
        v=df.mean_torque_Nm.to_numpy(); ratio=v/v[0]; expected=1-df.flux_loss_fraction.to_numpy()
        ok=bool(abs(ratio-expected).max()<.001)
        s=f'Mean torque: {v[0]:.5f}, {v[1]:.5f}, {v[2]:.5f} N m; corresponding ratios: {ratio[0]:.4f}, {ratio[1]:.4f}, {ratio[2]:.4f}.'
    elif name=='robot':
        v=df.velocity_rms_rad_s.to_numpy(); ok=bool((v[1:]<v[:-1]).all())
        s=f'Joint-velocity RMS: {v[0]:.5f}, {v[1]:.5f}, {v[2]:.5f} rad/s. Maximum relative discrepancy from the analytical steady-state RMS: {df.rms_relative_error.max()*100:.3f}%.'
    else:
        v=df.compressor_exit_T_K.to_numpy(); ok=bool((v[1:]>v[:-1]).all())
        s=f'Compressor outlet temperature: {v[0]:.4f}, {v[1]:.4f}, {v[2]:.4f} K. Maximum absolute net-shaft-power imbalance: {abs(df.shaft_net_hp).max():.3g} hp.'
    return ('Supported within the tested model and conditions' if ok else 'Inconclusive / expected trend not established'),s

env=json.loads((OUT/'environment.json').read_text())
checks=json.loads((OUT/'verification.json').read_text())
assert all(c['passed'] for c in checks)
intro='''# Physics-Based Simulation Model Evaluation & Feasibility Assessment

**Five distinct asset classes · Experiment date: October 28, 2026 (America/New_York)**

Five models completed, each with three conditions (15 cases total). These are feasibility and conditional physics-consistency experiments, not expert-reviewed verification of the project’s complete claim set. Two motor models use the same library but represent different asset classes and equations. Four classes reuse upstream plant models or a cycle example; the robot class reuses an engine with a locally specified minimal plant.

## Duplicate avoidance

The current shared Simulation model tab was exported before execution. Pengyu You had recorded centrifugal pumps, rolling-element bearings and power transformers; these were excluded. The Xuanyi Zhang and Jiatong Liu fields were empty. The selected classes were lithium-ion batteries, induction motors, PMSMs, gas turbines and robot actuators. Absence from the register is the evidence available for avoiding duplicate work; it cannot rule out unrecorded teammate work. No assignment row was changed.

## Evaluation scope

A conditional claim is marked supported only when all three solves complete, numeric outputs are finite, applicable consistency checks pass, and the stated directional or proportional comparison holds. These labels are internal model-consistency verdicts. No measurement uncertainty, independent operating-data validation, expert review or universal fault-identification performance is established. An out-of-scope fault mechanism should be labelled inconclusive rather than refuted.

Health labels denote reference parameters, not independently validated healthy equipment. Intervention levels are sensitivity settings. Timings below are one local measurement, including model setup and execution but excluding package import, installation, figure export and report generation. They are not HPML speedup benchmarks.
'''
parts=[intro]; cards=[]
for name,info in INFO.items():
    status=json.loads((OUT/f'{name}_status.json').read_text()); assert status['status']=='passed'
    df=pd.read_csv(OUT/f'{name}_metrics.csv')
    verdict,obs=observed(name,df)
    text=f"# {info['title']}\n\n"
    for title,key in [('Reusable implementation','reuse'),('Governing physics','physics'),('Experiment protocol','protocol'),('Claim tested','claim')]:
        text+=f'## {title}\n\n{info[key]}\n\n'
    text+=f'## Measured results\n\n{obs}\n\n**Verdict: {verdict}.**\n\n{mdtable(df)}\n\n![Simulation result](../results/{name}.png)\n\n'
    text+=f"## Limitations\n\n{info['limitations']}\n\n## Feasibility recommendation\n\n{info['feasibility']}\n\n## Source and artifacts\n\n[Official upstream source]({info['source']}). Numerical results: `results/{name}_metrics.csv`; raw cases and status JSON are in `results/`. Reproduction code: `scripts/run_models.py`.\n"
    (REPORT/f'{name}_report.md').write_text(text)
    parts.append(text.replace('# '+info['title'],'## '+info['title'],1))
    encoded=base64.b64encode((OUT/f'{name}.png').read_bytes()).decode()
    section=f'<section><h2>{html.escape(info["title"])}</h2>'
    for title,key in [('Reusable implementation','reuse'),('Governing physics','physics'),('Experiment protocol','protocol'),('Claim tested','claim')]:
        section+=f'<h3>{title}</h3><p>{html.escape(info[key])}</p>'
    section+=f'<h3>Measured results</h3><p>{html.escape(obs)}</p><p class="verdict">{verdict}</p>'
    section+=f'<img src="data:image/png;base64,{encoded}" alt="{name} simulation result"><div class="table">'+df.to_html(index=False,float_format=lambda x:f'{x:.6g}')+'</div>'
    section+=f'<h3>Limitations</h3><p>{html.escape(info["limitations"])}</p><h3>Feasibility recommendation</h3><p>{html.escape(info["feasibility"])}</p><p><a href="{info["source"]}">Official upstream source</a></p></section>'
    cards.append(section)

ending='''## Cross-model recommendation and next steps

1. Start pipeline integration with the battery SEI/voltage case, PMSM uniform-flux/torque case and actuator damping/velocity case. Restrict claims to the stated interventions and operating conditions.
2. Treat the induction-machine result as symmetric resistance sensitivity. Select an asymmetric model before attempting broken bars or winding-short verification.
3. Treat pyCycle as an installation/design-solve feasibility success. Freeze a healthy geometry and run off-design efficiency and flow-capacity perturbations before engine fault claims.
4. Expose a consistent simulation interface with model ID, operating condition, fault parameter, units, seed (where relevant), time vector and sensor channels. Return an explicit out-of-scope status when a requested fault is unsupported. MCP integration is proposed, not implemented here.
5. For HPML work, benchmark repeated serial sweeps first, then independent process-based sweeps with controlled thread counts and identical outputs. Train a surrogate only after a parameter/operating-condition grid and held-out scenarios exist. No parallel speedup or surrogate accuracy is claimed by these 15 cases.

## Reproduction

From the project root, with Python 3.12 and suitable platform wheels:

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements-lock.txt
.venv/bin/python scripts/run_models.py
.venv/bin/python scripts/verify_results.py
.venv/bin/python scripts/build_reports.py
```

The retained `provenance/simple_turbojet.py` and `provenance/robot.xml` are part of the experiment source. Individual model names may be passed to run_models.py to rerun only those cases. A rerun overwrites the corresponding result files. Full package versions are pinned in requirements-lock.txt. The numerical checks are physics/sanity checks, not independent real-equipment validation.
'''
ending+='\n## Environment\n\n```json\n'+json.dumps(env,indent=2)+'\n```\n'
ending+=f'\n## Verification\n\nAll {len(checks)} recorded checks passed. See `results/verification.json` for per-check tolerances and measured errors.\n'
(REPORT/'five_model_report.md').write_text('\n\n'.join(parts+[ending]))
style='''body{font:16px/1.65 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:#203247;background:#edf2f6;margin:0}main{max-width:1040px;margin:32px auto;background:white;padding:48px;border-radius:16px}h1{font-size:34px;line-height:1.2;color:#102a43}h2{color:#153e60;line-height:1.3}h3{margin-bottom:6px;font-size:18px}section{border-top:2px solid #dce5ee;padding-top:26px;margin-top:36px}p{margin-top:6px}img{display:block;max-width:850px;width:100%;margin:20px auto}.verdict{background:#e5f4ed;border-left:4px solid #21805a;padding:12px}.table{overflow-x:auto}table{border-collapse:collapse;font-size:12px;width:100%}th,td{padding:8px;border-bottom:1px solid #dce5ee;text-align:right}th{background:#eaf0f6}a{color:#1761a0}.sub{color:#61788e}pre{white-space:pre-wrap;background:#f2f5f8;padding:16px}@media print{body{background:white}main{margin:0;padding:0}section{break-before:page}img{max-height:320px;object-fit:contain}table{font-size:9px}a{color:inherit}}'''
header='<h1>Physics-Based Simulation Model Evaluation</h1><p class="sub">Five asset classes · 15 executed cases · October 28, 2026</p>'
header+='<p>电池、感应电机、永磁同步电机、燃气轮机、机器人执行器各运行健康基线和两个退化等级。已排除共享登记表中的离心泵、滚动轴承和变压器。详细实验协议、数值结果与模型限制如下。</p>'
header+='<p>All five model runs completed. These results establish conditional feasibility and model consistency, not independent fault-diagnosis validation. The gas-turbine experiment is a design sensitivity scan; the robot plant is a local one-link model. No assignment row in the shared document was changed.</p>'
header+=f'<p class="verdict">All {len(checks)} numerical and physical consistency checks passed.</p>'
footer='<section><h2>Reproduction and evaluation scope</h2><p>See five_model_report.md for complete reproduction instructions, sources, duplicate-avoidance evidence, verdict criteria and next steps. The individual reports and raw CSV files accompany this self-contained HTML.</p><pre>'+html.escape(ending)+'</pre></section>'
(REPORT/'five_model_report.html').write_text('<!doctype html><html lang="en"><meta charset="utf-8"><title>Five Model Simulation Report</title><style>'+style+'</style><main>'+header+''.join(cards)+footer+'</main></html>')
files=sorted(p for folder in ['scripts','results','reports','provenance'] for p in (ROOT/folder).rglob('*') if p.is_file() and '__pycache__' not in str(p))
(ROOT/'manifest.sha256').write_text('\n'.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(ROOT)) for p in files)+'\n')
print('Created five individual reports, combined Markdown and self-contained HTML.')
