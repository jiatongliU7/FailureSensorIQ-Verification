# Gas turbine / turbojet — compressor efficiency sensitivity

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
