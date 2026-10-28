# Physics-Based Simulation Model Evaluation & Feasibility Assessment

**Five distinct asset classes · Experiment date: October 28, 2026 (America/New_York)**

Five models completed, each with three conditions (15 cases total). These are feasibility and conditional physics-consistency experiments, not expert-reviewed verification of the project’s complete claim set. Two motor models use the same library but represent different asset classes and equations. Four classes reuse upstream plant models or a cycle example; the robot class reuses an engine with a locally specified minimal plant.

## Duplicate avoidance

The current shared Simulation model tab was exported before execution. Pengyu You had recorded centrifugal pumps, rolling-element bearings and power transformers; these were excluded. The Xuanyi Zhang and Jiatong Liu fields were empty. The selected classes were lithium-ion batteries, induction motors, PMSMs, gas turbines and robot actuators. Absence from the register is the evidence available for avoiding duplicate work; it cannot rule out unrecorded teammate work. No assignment row was changed.

## Evaluation scope

A conditional claim is marked supported only when all three solves complete, numeric outputs are finite, applicable consistency checks pass, and the stated directional or proportional comparison holds. These labels are internal model-consistency verdicts. No measurement uncertainty, independent operating-data validation, expert review or universal fault-identification performance is established. An out-of-scope fault mechanism should be labelled inconclusive rather than refuted.

Health labels denote reference parameters, not independently validated healthy equipment. Intervention levels are sensitivity settings. Timings below are one local measurement, including model setup and execution but excluding package import, installation, figure export and report generation. They are not HPML speedup benchmarks.


## Lithium-ion battery — SEI film growth sensitivity

## Reusable implementation

Native PyBaMM Single Particle Model with electrolyte (SPMe), solvent-diffusion-limited SEI submodel, and built-in OKane2022 parameters. The local wrapper changes initial SEI film thickness and runs a discharge.

## Governing physics

The electrochemical model resolves particle diffusion, electrolyte transport and electrode potentials. The SEI submodel adds a film overpotential and consumes lithium through side reactions. Here initial film thickness is the intervention; it is not inferred from a measured aged cell.

## Experiment protocol

Three initial SEI thickness multipliers: 1× baseline, 10× and 50×. All use 5 A constant discharge, identical remaining built-in parameters, and at most 3,600 s simulation time. Each run stops at its voltage event if encountered earlier. Curves are resampled to 361 points within each solution interval. Baseline means the model reference condition, not zero SEI.

## Claim tested

Under the specified discharge conditions, increasing initial SEI film thickness lowers terminal voltage at 1,800 s.

## Measured results

Voltage at 1,800 s: 3.50491, 3.49153, 3.43200 V. Baseline-to-largest-intervention change: -0.07292 V.

**Verdict: Supported within the tested model and conditions.**

| sei_factor | initial_sei_m | end_time_s | capacity_Ah | voltage_at_1800s_V | termination | wall_s |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 5e-09 | 3543.88 | 4.92205 | 3.50491 | event: Minimum voltage [V] | 0.349289 |
| 10 | 5e-08 | 3542.07 | 4.91954 | 3.49153 | event: Minimum voltage [V] | 0.264872 |
| 50 | 2.5e-07 | 3532.35 | 4.90605 | 3.432 | event: Minimum voltage [V] | 0.266554 |

![Simulation result](../results/battery.png)

## Limitations

Thickness factors are sensitivity settings, not calibrated aging stages. Changing film thickness alone does not reconstruct the lithium inventory and cycling history of a real aged cell. This run does not validate long-term capacity fade, plating, particle cracking or thermal runaway. Capacity here means discharged charge up to the simulated endpoint, not independently measured full-cell capacity.

## Feasibility recommendation

Recommended first integration candidate for voltage/current claims with explicit chemistry, SOC and operating conditions. Add cycling, temperature/load sweeps and independent cell validation before claiming degradation prognosis.

## Source and artifacts

[Official upstream source](https://github.com/pybamm-team/PyBaMM). Numerical results: `results/battery_metrics.csv`; raw cases and status JSON are in `results/`. Reproduction code: `scripts/run_models.py`.


## Induction motor — stator resistance degradation proxy

## Reusable implementation

Native motulator InductionMachine and InductionMachinePars. SciPy integrates the upstream electrical state derivatives. Local code supplies voltage and externally imposed shaft speed; it does not reimplement the machine equations.

## Governing physics

The symmetric Γ-equivalent circuit evolves complex stator and rotor flux linkages. Stator and rotor resistances, main and leakage inductances determine current and electromagnetic torque. A higher stator resistance is a lumped thermal/electrical parameter change, not a geometrically resolved winding defect.

## Experiment protocol

Stator resistance 3.7, 5.55 and 7.4 Ω; rotor resistance 2.1 Ω; main inductance 0.224 H; leakage inductance 0.021 H; two pole pairs. Balanced 50 Hz voltage space vector of peak magnitude 325 V, imposed shaft speed 1,450 rpm. Simulate 2 s from zero flux; evaluate the final 0.5 s. The prime mover/dynamometer holding speed is implicit.

## Claim tested

At the specified fixed voltage, frequency and shaft speed, increased stator resistance lowers mean electromagnetic torque.

## Measured results

Mean torque: 14.10199, 13.31234, 12.57233 N m. Largest-intervention change: -10.85%.

**Verdict: Supported within the tested model and conditions.**

| resistance_factor | phase_a_rms_A | mean_torque_Nm | stator_copper_loss_W | wall_s |
| --- | --- | --- | --- | --- |
| 1 | 4.83893 | 14.102 | 259.909 | 0.695179 |
| 1.5 | 4.70154 | 13.3123 | 368.04 | 0.677982 |
| 2 | 4.56904 | 12.5723 | 463.451 | 0.678679 |

![Simulation result](../results/induction_motor.png)

## Limitations

No shaft acceleration, temperature feedback, winding asymmetry, rotor-bar geometry or fault-generated negative-sequence current is simulated. This experiment cannot verify broken-rotor-bar sidebands, inter-turn short circuits, eccentricity or bearing vibration. RMS is phase-A RMS; the quoted copper loss is 3 Rs Irms².

## Feasibility recommendation

Usable immediately for symmetric parameter-sensitivity claims. The project’s specific broken-bar and short-circuit claims require an asymmetric winding/coupled-circuit extension or another simulator.

## Source and artifacts

[Official upstream source](https://github.com/Aalto-Electric-Drives/motulator). Numerical results: `results/induction_motor_metrics.csv`; raw cases and status JSON are in `results/`. Reproduction code: `scripts/run_models.py`.


## Permanent-magnet synchronous motor — uniform demagnetization

## Reusable implementation

Native motulator SynchronousMachine and SynchronousMachinePars with a local ideal current-control wrapper.

## Governing physics

The rotor-frame flux model computes d/q currents and electromagnetic torque. With equal d/q inductances, reluctance torque vanishes and torque is proportional to permanent-magnet flux times q-axis current: τ = 1.5 p ψf iq. Uniform demagnetization is represented by reducing ψf.

## Experiment protocol

Three pole pairs, Rs = 0.5 Ω, Ld = Lq = 5 mH, reference magnet flux linkage 0.15 Wb. Flux reductions 0%, 15% and 30%; externally imposed mechanical speed 100 rad/s. The ideal PI current loop commands id = 0 A and iq = 5 A, with state-based voltage compensation and no inverter voltage/current saturation. Simulate 0.5 s; evaluate 0.4–0.5 s.

## Claim tested

At regulated q-axis current, uniform magnet-flux loss reduces mean torque in the same proportion.

## Measured results

Mean torque: 3.37500, 2.86875, 2.36250 N m; corresponding ratios: 1.0000, 0.8500, 0.7000.

**Verdict: Supported within the tested model and conditions.**

| flux_loss_fraction | mean_iq_A | mean_torque_Nm | wall_s |
| --- | --- | --- | --- |
| 0 | 5 | 3.375 | 0.329269 |
| 0.15 | 5 | 2.86875 | 0.322284 |
| 0.3 | 5 | 2.3625 | 0.31543 |

![Simulation result](../results/pmsm.png)

## Limitations

The controller has ideal model-state feedback. This validates an operating-condition-dependent constitutive trend, not a diagnostic algorithm. Local demagnetization, inter-turn faults, negative-sequence current, switching harmonics and torque-ripple fault signatures are outside this symmetric model. Imposed speed excludes mechanical speed-drop predictions.

## Feasibility recommendation

Recommended for a narrow uniform-flux-loss versus torque claim. Requires richer magnetic/spatial or winding models for localized faults and harmonic diagnosis.

## Source and artifacts

[Official upstream source](https://github.com/Aalto-Electric-Drives/motulator). Numerical results: `results/pmsm_metrics.csv`; raw cases and status JSON are in `results/`. Reproduction code: `scripts/run_models.py`.


## Robot actuator — increased joint viscous damping

## Reusable implementation

MuJoCo native rigid-body dynamics engine. A local MJCF file defines a single rigid link and revolute actuator; this is engine reuse with a new minimal plant, not a reused validated industrial robot.

## Governing physics

For the free, gravity-free hinge, J q̈ + b q̇ = τ. Viscous damping opposes joint velocity. The rigid-body inertia is computed by MuJoCo from a 2 kg capsule extending 0.5 m from the pivot, with 0.04 m radius.

## Experiment protocol

Damping coefficients 0.1, 1 and 3 N m s/rad. Apply a 1 N m amplitude, 0.5 Hz sinusoidal motor torque. Simulate 10 s at a 1 ms timestep with implicitfast integration; evaluate velocity RMS over 5–10 s. Gravity, contact, joint limits and feedback control are absent. Compare with the analytical steady-state RMS = 1 / sqrt(2[b² + (Jω)²]).

## Claim tested

Under fixed sinusoidal torque excitation, higher viscous joint damping reduces joint-velocity RMS.

## Measured results

Joint-velocity RMS: 1.25218, 0.61755, 0.23167 rad/s. Maximum relative discrepancy from the analytical steady-state RMS: 0.072%.

**Verdict: Supported within the tested model and conditions.**

| damping_Nm_s_rad | inertia_kg_m2 | velocity_rms_rad_s | analytic_steady_rms_rad_s | rms_relative_error | wall_s |
| --- | --- | --- | --- | --- | --- |
| 0.1 | 0.176991 | 1.25218 | 1.25162 | 0.000445874 | 0.0496899 |
| 1 | 0.176991 | 0.617553 | 0.617997 | 0.000718639 | 0.0357851 |
| 3 | 0.176991 | 0.231668 | 0.231755 | 0.00037443 | 0.0352288 |

![Simulation result](../results/robot.png)

## Limitations

A one-link actuator is a feasibility plant, not a calibrated multi-axis manipulator. No backlash, Coulomb friction, sensor faults, collisions or ROS communications are included. Reduced speed is conditional on fixed applied torque; a real closed-loop controller could instead raise motor effort.

## Feasibility recommendation

Fast deterministic candidate for damping and actuator-response claims; next reuse a real robot model, add realistic control and validate friction parameters. PyBullet was attempted but could not compile because the local Xcode C++ toolchain was unavailable; MuJoCo wheel installation succeeded.

## Source and artifacts

[Official upstream source](https://github.com/google-deepmind/mujoco). Numerical results: `results/robot_metrics.csv`; raw cases and status JSON are in `results/`. Reproduction code: `scripts/run_models.py`.


## Gas turbine / turbojet — compressor efficiency sensitivity

## Reusable implementation

Unmodified pyCycle 4.4.0 official simple_turbojet.py, imported locally. The wrapper instantiates its Turbojet design model with OpenMDAO; the official multipoint off-design class is not run.

## Governing physics

A component-based thermodynamic cycle couples flight conditions, inlet, compressor, combustor, turbine, nozzle and shaft. Nonlinear balances match target thrust, turbine-inlet temperature and net shaft power. Compressor efficiency changes compression temperature and required turbine work.

## Experiment protocol

Sea-level altitude, Mach 10⁻⁶, compressor pressure ratio 13.5, reference compressor efficiency 0.83, turbine efficiency 0.86, target thrust 11,800 lbf and turbine-inlet temperature 2,370 °R. Relative compressor-efficiency reductions 0%, 5% and 10%. The design solve is repeated independently at each efficiency, so mass flow and implied sizing may change. Newton nonconvergence raises an error; target thrust and shaft balance are checked.

## Claim tested

At fixed design pressure ratio and the stated cycle constraints, lower compressor efficiency increases compressor outlet temperature.

## Measured results

Compressor outlet temperature: 659.8672, 678.7227, 699.5508 K. Maximum absolute net-shaft-power imbalance: 1.21e-06 hp.

**Verdict: Supported within the tested model and conditions.**

| compressor_eff_loss_fraction | compressor_efficiency | compressor_exit_T_K | fuel_flow_lbm_s | TSFC_lbm_lbf_h | net_thrust_lbf | mass_flow_lbm_s | shaft_net_hp | wall_s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | 0.83 | 659.867 | 2.61736 | 0.798517 | 11800 | 147.333 | 3.44278e-08 | 0.591833 |
| 0.05 | 0.7885 | 678.723 | 2.65309 | 0.809419 | 11800 | 153.475 | 1.20936e-06 | 0.582995 |
| 0.1 | 0.747 | 699.551 | 2.70254 | 0.824503 | 11800 | 161.296 | 9.23051e-08 | 0.58593 |

![Simulation result](../results/gas_turbine.png)

## Limitations

This is a design-point sensitivity scan, not a fixed-geometry fault trajectory, matched off-design degradation experiment, C-MAPSS run or turbofan simulation. Re-solving the design can alter flow sizing. Do not infer field thrust loss, fuel-use growth or RUL directly. No compressor fouling law, erosion kinetics or sensor faults are implemented.

## Feasibility recommendation

Installation and coupled thermodynamic solve are feasible. Conditional candidate: first establish a healthy fixed design, freeze geometry/map scales, and inject efficiency/flow-capacity changes in off-design mode before using this as engine fault verification.

## Source and artifacts

[Official upstream source](https://github.com/OpenMDAO/pyCycle/blob/4.4.0/example_cycles/simple_turbojet.py). Numerical results: `results/gas_turbine_metrics.csv`; raw cases and status JSON are in `results/`. Reproduction code: `scripts/run_models.py`.


## Cross-model recommendation and next steps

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

## Environment

```json
{
  "python": "3.12.2",
  "platform": "macOS-26.6.2-arm64-arm-64bit",
  "versions": {
    "pybamm": "26.10.1.1",
    "motulator": "0.20.0",
    "mujoco": "3.17.0",
    "om-pycycle": "4.4.0",
    "openmdao": "3.45.2",
    "numpy": "2.3.5",
    "scipy": "1.18.1"
  }
}
```

## Verification

All 38 recorded checks passed. See `results/verification.json` for per-check tolerances and measured errors.
