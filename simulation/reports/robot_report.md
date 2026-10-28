# Robot actuator — increased joint viscous damping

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
