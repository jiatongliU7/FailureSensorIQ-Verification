# Permanent-magnet synchronous motor — uniform demagnetization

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
