# Lithium-ion battery — SEI film growth sensitivity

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
