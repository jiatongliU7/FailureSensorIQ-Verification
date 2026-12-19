# V8-CASE-v2.0 steady-state acceptance

The solver now uses coupled steady features and a simulated vibration window. Parameters remain illustrative, realPumpValidated=false and CWRU scope is unchanged. These checks omit PB/OA screening, effect ratios and relation verdicts.

## Interface changes

Schema 3.0 adds case execution alongside schema 2.0. The registered domain includes 15/25/35 °C and NOM or PB01–PB44. Acceptance covers only two nominal OP05 cases.

## Historical 1,800 s transient


Healthy OP05 started at its own equilibrium. The proposed fault run would have started at healthy equilibrium with the fault applied. No nonzero fault ran on that branch.

| Quantity | Healthy equilibrium | Final value at 1,800 s | Difference |
|---|---:|---:|---:|
| omega_rad_s | 266.586076392389 | 266.586076392389 | 0 |
| Q_delivery_m3_s | 0.0146923298127001 | 0.0146923298127001 | 1.73472e-18 |
| T_bearing_C | 65.3074108366775 | 65.3074108366775 | -1.42109e-14 |
| T_oil_C | 59.0194547461558 | 59.0194547461558 | 0 |
| T_fluid_C | 25.0277056435844 | 25.0277056435844 | 0 |
| shaft_power_W | 6948.46819850479 | 6948.46819850479 | 1.81899e-12 |

The healthy trajectory repeated its initial equilibrium to rounding precision. Core checks took 4,144.40 s (69.07 min). Communication-window checks were suspended before completion. The new protocol compares each case at its own steady state without fitting to fault effects.

## Measured wall time

| Phase (s) | Healthy OP05 | L1 unbalance OP05 |
|---|---:|---:|
| initialization_s | 0.084 | 0.078 |
| integration_s | 438.655 | 438.307 |
| balance_s | 8.300 | 9.043 |
| postprocess_s | 467.360 | 531.703 |
| storage_s | 66.466 | 64.490 |
| unattributed_overhead_s | 7.023 | 7.473 |
| Response serialization and call overhead | 2.212 | 2.182 |
| Total including healthy output recovery | 990.101 | 1053.277 |

The first healthy computation took 987.849 s. Serialization failed after numerical acceptance. Recovery took 2.252 s without recomputing trajectories. The reported total combines both intervals. Unbalance ran in one call. Unallocated overhead includes phases missing from the original receipt.

Both cases passed steady-state, three-level refinement, state, modal, contact and feature checks. Mean SKF friction from the fine window confirmed equilibrium. The final fixed-point window served as the first refinement level. Raw trajectories, grids and conservation records remain in the local archive.

## Numerical checks

| Quantity | Healthy | L1 unbalance | Budget |
|---|---:|---:|---|
| Speed difference (rad/s) | 5.68434e-14 | 1.33014e-11 | 1e-5 |
| Flow difference (m³/s) | 1.73472e-18 | 8.89913e-16 | 1e-8 |
| Maximum temperature difference (K) | 2.19984e-11 | 1.66527e-08 | 1e-4 |
| Maximum friction or shaft power difference (W) | 3.5314e-11 | 2.67957e-08 | 1e-3 |
| Maximum feature error / numerical budget | 1.2112e-08 | 1.5895e-08 | ≤1, independent of fault effect |
| Fine-grid displacement_m difference | 1.98729e-15 | 2.1867e-15 | 5e-08 |
| Fine-grid tilt_rad difference | 3.18369e-16 | 2.02117e-16 | 1.66667e-07 |
| Fine-grid contact_peak_m difference | 9.19729e-16 | 9.93942e-16 | 5e-08 |
| Fine-grid mode_Hz difference | 7.31823e-06 | 3.65664e-06 | 0.1 |

The two finest levels meet absolute budgets. The original state_convergence files retain all differences, observed orders and monotonicity. Numerical convergence alone cannot establish physical validity.

The [recovery record](config/case_IMPLEMENTATION_NOTES.md) documents JSON key mapping and null handling. Original failure receipts remain intact. The energy balance covers modeled slow losses only.

Neither case used the authorized constraint exception. Local receipts retain the full guard checks.

## Absolute readings

| Feature | Healthy | L1 unbalance | Unit |
|---|---:|---:|---|
| speed.mean_rpm | 2545.70950861 | 2545.70950446 | rpm |
| pressure.flange_difference_mean_Pa | 332949.197994 | 332949.19698 | Pa |
| power.shaft_mean_W | 6948.46828626 | 6948.46912744 | W |
| temperature.bearing_mean_C | 65.3074676333 | 65.3080120513 | degC |
| temperature.fluid_mean_C | 25.0277056436 | 25.027705644 | degC |
| fluid_leakage.mean_mL_min | 0.00669357667524 | 0.00669357665545 | mL/min |
| length_measurement.relative_y_1x_peak | 0.0153521293818 | 0.0386874045263 | um |
| vibration.housing_y_1x_peak | 0.00410774797822 | 0.0103515249454 | m/s2 |

All ten classes carry qualification fields. Housing Z, oil leakage and debris remain null. OP05 lies outside the separate TIME experiment. Slow variables are empty. The saved previews cannot support spectral checks.

## Cross-axis assumption

For each feature use Bz = max(abs(Fx), abs(Fy)) only for cross-axis sensitivity. Add Bz to the other radial magnitude to obtain Rperp. Z remains null. Misalignment or unbalance may exceed the assumed bound.

## Compatibility

The historical checks passed 56/56 legacy tests (32+6 MATLAB and 18 Python) and 166/166 new tests (158 MATLAB and 8 Python). OP06 values, times, raw states and accepted grids matched under isequaln, excluding paths and wall time. Three frozen sets passed their original SHA checks.

## Stage 5 planning estimates

The following projections extrapolate from two observed cases. Outer-race faults, L3, PB endpoints and parallel efficiency were unmeasured and may be slower.

| Selected parameters | Powered cases | Serial h | Ideal 8 workers h | Ideal 16 workers h |
|---|---:|---:|---:|---:|
| m=3 | 1431 | 393.56–418.68 | 49.51–52.66 | 25.03–26.62 |
| 4<=m<=15 | 2079 | 571.78–608.27 | 71.78–76.36 | 36.30–38.62 |
| 16<=m<=31 | 3375 | 928.22–987.45 | 116.34–123.76 | 58.58–62.32 |

The estimate sums ceil(N_phase/workers) across phase barriers. At 60–80% efficiency divide ideal times by 0.6–0.8. Memory, I/O and MATLAB license constraints remain unverified.

TIME requires 444 integrations and 71 initial states. The historical estimate was 11.51 min. Eligible cases add up to 111, 183 or 327 quasi-static blocks of three integrations each. The [budget](config/case_RUNTIME_BUDGET.json) counts repeated calls without caching.

Failure isolation, threshold comparisons, length definitions and environmental vetoes remain unchanged. All 40 parameters remain registered, including thermal capacity and inertia. Inertia still affects TIME. This acceptance covered individual cases before Stage 5.
