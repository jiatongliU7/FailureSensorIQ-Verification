# Induction motor — stator resistance degradation proxy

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
