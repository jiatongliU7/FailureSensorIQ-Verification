# Pump surrogate evaluation, round 2 (SURROGATE-v0.2)

**Linear interpolation had the lowest mean error on both splits. The local MCP service now uses it for supported requests without an exact match.** In the primary L2 test, interpolation and the residual MLP with a signed log transform both reproduced all 423 verdicts. Interpolation had lower macro NRMSE and shorter inference time than the transformed residual MLP. The original MLP was fastest overall.

## Primary result · Split B predicts L2 from L1 and L3

At 25 °C, the evaluation covered 7 faults and 9 operating points. The development set contained 126 L1/L3 cases and 9 healthy references. We held out OP05 for validation, locked the selected settings and refit on all 135 development cases. The 63 L2 cases were reserved for testing. Outer-race defects had only L3 data and were excluded from split B.

Lower normalized root mean squared error (NRMSE) and shorter inference time are better. Higher agreement means more of the simulation verdicts were reproduced. MLP stands for multilayer perceptron. The log variants use a signed log transform.

| Method | Macro NRMSE ↓ | Agreement (%) ↑ | Inference (µs) ↓ |
| --- | ---: | ---: | ---: |
| Linear interpolation | 0.1517 | 100.00 | 112.72 |
| Original MLP | 0.2422 ± 0.0263 | 86.90 ± 1.40 | 14.16 ± 0.40 |
| Residual MLP | 0.1623 ± 0.0088 | 98.91 ± 1.68 | 133.70 ± 1.11 |
| Original MLP + signed log | 0.2672 ± 0.0284 | 98.63 ± 0.20 | 18.31 ± 0.12 |
| Residual MLP + signed log | 0.1580 ± 0.0121 | 100.00 | 156.07 ± 30.00 |

The full simulation classified 12 responses as detectable, 411 as undetectable and 0 as borderline. Interpolation reproduced every verdict, including 9 seal leakage detections and 3 unbalance vibration detections.

**The 100% agreement applies to this test set using archived instrument thresholds and numerical error bounds.** Always predicting “undetectable” would give 97.16% agreement. The score alone cannot establish the accuracy of continuous predictions or guarantee detection at new operating points.

### Split B · NRMSE by sensor

| Sensor | Linear interpolation | Original MLP | Residual MLP | Original MLP + signed log | Residual MLP + signed log |
| --- | ---: | ---: | ---: | ---: | ---: |
| Process fluid leakage | 0.3095 | 0.1907 ± 0.0759 | 0.3133 ± 0.0014 | **0.0985 ± 0.0344** | 0.3096 ± 0.0002 |
| Length | **0.1033** | 0.1771 ± 0.0207 | 0.1155 ± 0.0046 | 0.1442 ± 0.0079 | 0.1159 ± 0.0038 |
| Power | **0.0352** | 0.1569 ± 0.0154 | 0.0395 ± 0.0019 | 0.2810 ± 0.0741 | 0.0532 ± 0.0400 |
| Pressure | **0.0038** | 0.1463 ± 0.0235 | 0.0114 ± 0.0070 | 0.1948 ± 0.1299 | 0.0065 ± 0.0060 |
| Speed | **0.0356** | 0.1357 ± 0.0211 | 0.0386 ± 0.0015 | 0.3155 ± 0.0682 | 0.0489 ± 0.0293 |
| Temperature | 0.0817 | 0.3246 ± 0.1277 | 0.1196 ± 0.0484 | 0.2626 ± 0.0065 | **0.0778 ± 0.0047** |
| Vibration | **0.4931** | 0.5641 ± 0.0428 | 0.4979 ± 0.0026 | 0.5736 ± 0.0080 | 0.4944 ± 0.0012 |

Both direct MLP variants improved on interpolation for process fluid leakage. The residual MLP with a signed log transform had a small advantage for temperature, less than its own standard deviation across seeds. Interpolation led for length, power, pressure, speed and vibration. Vibration had the highest interpolation error.

## Secondary result · Split A holds out each operating point from OP01 to OP09

Each fold held out every temperature and severity at one operating point for testing and used a different operating point for validation. Each fold used 273 training cases and 39 validation cases. After locking the settings, we refit on 312 cases and tested on the remaining 39. The nine folds contributed 324 fault cases to the scores.

When a corner of the rectangular grid was held out, the baseline extrapolated linearly from the nearest triangle. The MCP service rejects requests outside the full grid.

| Method | Macro NRMSE ↓ | Agreement (%) ↑ | Inference (µs) ↓ |
| --- | ---: | ---: | ---: |
| Linear interpolation | 0.0822 | 99.72 | 389.46 |
| Original MLP | 0.1167 ± 0.0164 | 89.04 ± 0.76 | 14.24 ± 0.06 |
| Residual MLP | 0.1258 ± 0.0158 | 93.90 ± 0.56 | 411.43 ± 0.39 |
| Original MLP + signed log | 0.3298 ± 0.0536 | 99.19 ± 0.34 | 19.05 ± 0.49 |
| Residual MLP + signed log | 15241.9393 ± 32681.9628 | 99.47 ± 0.25 | 418.10 ± 5.19 |

Interpolation matched 2,172 of 2,178 verdicts. It identified all 138 detectable responses and produced 6 false alarms, all for vibration.

**The extreme error for the residual MLP with a signed log transform is included in the results.** With OP05 held out and seed 37, the simulated change in leakage for L1 seal damage at 25 °C was +0.17405 mL/min. The model predicted about −23.38 million mL/min. The inverse log transform amplified the residual error. High verdict agreement can conceal errors of this size. We retained every prediction and seed without clipping or retraining.

### Split A · NRMSE by sensor

| Sensor | Linear interpolation | Original MLP | Residual MLP | Original MLP + signed log | Residual MLP + signed log |
| --- | ---: | ---: | ---: | ---: | ---: |
| Process fluid leakage | **0.0218** | 0.0821 ± 0.0104 | 0.0294 ± 0.0062 | 0.6213 ± 0.1590 | 106439.9057 ± 228242.9292 |
| Length | **0.0441** | 0.0530 ± 0.0059 | 0.0901 ± 0.0078 | 0.0626 ± 0.0106 | 0.0801 ± 0.0134 |
| Power | **0.0208** | 0.0783 ± 0.0127 | 0.0300 ± 0.0048 | 0.3437 ± 0.0859 | 0.2378 ± 0.4135 |
| Pressure | **0.0257** | 0.0800 ± 0.0130 | 0.0368 ± 0.0089 | 0.3899 ± 0.1759 | 249.8747 ± 532.1590 |
| Speed | **0.0175** | 0.0633 ± 0.0112 | 0.0272 ± 0.0061 | 0.3664 ± 0.1033 | 2.4211 ± 5.3409 |
| Temperature | 0.4168 | **0.3951 ± 0.0562** | 0.6220 ± 0.0832 | 0.4278 ± 0.0644 | 1.0082 ± 0.9978 |
| Vibration | **0.0288** | 0.0651 ± 0.0110 | 0.0453 ± 0.0032 | 0.0967 ± 0.0254 | 0.0474 ± 0.0138 |

Only the original MLP achieved a lower mean error than interpolation for temperature. Interpolation led for the other six outputs. Bold entries in the sensor tables mark the lowest means. We did not test for statistical significance.

## Split A across both rounds

| Method | Round 1 NRMSE | Round 2 NRMSE | Round 1 agreement (%) | Round 2 agreement (%) | Round 1 (µs) | Round 2 (µs) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Linear interpolation | 0.0814 | 0.0822 | 99.55 | 99.72 | 263.76 | 389.46 |
| Original MLP | 0.1242 ± 0.0081 | 0.1167 ± 0.0164 | 88.96 ± 0.50 | 89.04 ± 0.76 | 14.20 ± 0.09 | 14.24 ± 0.06 |

Round 1 included 198 L3 fault cases and 1,332 eligible verdicts. It did not include split B. Round 2 added 126 L1/L2 cases. Because the test populations differ, the change in average scores cannot be attributed solely to the additional training data. The hashes of all 87 original round 1 files matched.

## Data, methods and verification

- **Data.** The 225 v1.10 steady-state cases and 126 cases from V1.11-SEV-L1L2 give 351 cases in total. The 27 healthy cases provide references. Changes are signed differences from the healthy case at the same operating point and temperature. We excluded healthy self-comparisons from the scores and kept vibration in m/s². Inputs included one-hot fault type with a healthy category, physical severity divided by the fault-specific L3 value, synchronous angular speed, pipe resistance and ambient temperature.
- **Model fitting.** The [evaluation protocol](../../README.md) and [configuration](../../round2/config.json) retain the four hyperparameter combinations from the first round. We generated residual targets by leaving out one operating point at a time within the fitting partition. This avoided zero errors at the interpolation nodes. Split B had no L2 training labels, so the residual model learned operating-point errors from L1 and L3. We applied the signed log transform when P95/P05 ≥ 100 for nonzero absolute targets in the fitting partition and scored predictions in physical units.
- **Metrics.** Results show the mean ± sample standard deviation over seeds 11, 23, 37, 53 and 71. We evaluated deterministic interpolation once and report its standard deviation as 0. We normalized each feature's RMSE by the RMS of its training changes, then averaged with equal weights within each sensor and across sensors. Two additional outer-race BPFO harmonics contributed only to the joint verdict. Agreement pools all eligible case–sensor pairs.
- **Test integrity.** Hyperparameters were chosen using validation scores alone and locked before the test predictions. Each fold, method and seed received one test evaluation. The two splits overlap. We selected the service method by the prespecified mean NRMSE on split B without a separate deployment test. The audit checked 42 sets of scores and 240 detection counts using saved results without rerunning test inference.
- **Timing.** Benchmarks used an Apple M5 Pro with 64 GB of memory and PyTorch 2.14.1 in single-threaded CPU eager mode with float32. Transformations and NumPy/SciPy interpolation used float64. With batch size 1 we used 100 warm-up calls and 1,000 timed calls per fold and seed, averaging across folds first. Residual inference includes interpolation. Timings exclude categorical encoding, loading, I/O, threshold evaluation and MCP communication. Historical MATLAB runs on GCP took a median of 3,446.4 seconds per case and 3,410.4 seconds for the 63 split B test cases. Those runs used different hardware and workloads.
- [Round 1 report](../v110_round1/SUMMARY.md) · [Evaluation guide](../../README.md)
- **Service checks.** The [local MCP service](../../../pump_mcp/README.md) retains 255 original records and adds 126 cases. It checks the table first. For supported missing inputs it interpolates on the full steady-state grid and returns signed changes and scope warnings. Outer-race severity extrapolation and near-resonance support cases are excluded. The L1/L2 support cases lack a separate corrected modal review. The service applies a conservative 20% clearance screen using the lowest L3 mode and twice the synchronous frequency (2×). All 29/29 offline tests passed. For 44 off-grid inputs, all 296 changes matched the evaluation implementation.

## Detection counts from full simulations at 25 °C

Each cell counts detections across 9 operating points. A 0 means that none of the 9 points had a detection. A dash (—) means that the level was unavailable or no steady-state response could be assessed. Coast-down time requires a separate experiment. Oil debris and lubricating oil leakage are unmodeled.

The totals were 9/423 at L1, 12/423 at L2 and 45/486 at L3. These counts are descriptive and leave the formal verdicts unchanged. The [80-row CSV](detection_counts_25C.csv) lists the operating points and reasons for missing entries.

| Claim | Fault | Sensor | L1 | L2 | L3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| PA001 | Bearing outer-race defect | Coast-down time | — | — | — |
| PA002 | Bearing outer-race defect | Process fluid leakage | — | — | 0 |
| PA003 | Bearing outer-race defect | Length | — | — | 0 |
| PA004 | Bearing outer-race defect | Oil debris | — | — | — |
| PA005 | Bearing outer-race defect | Lubricating oil leakage | — | — | — |
| PA006 | Bearing outer-race defect | Power | — | — | 0 |
| PA007 | Bearing outer-race defect | Pressure | — | — | 0 |
| PA008 | Bearing outer-race defect | Speed | — | — | 0 |
| PA009 | Bearing outer-race defect | Temperature | — | — | 0 |
| PA010 | Bearing outer-race defect | Vibration | — | — | 9 |
| PA011 | Bearing wear | Coast-down time | — | — | — |
| PA012 | Bearing wear | Process fluid leakage | 0 | 0 | 0 |
| PA013 | Bearing wear | Length | 0 | 0 | 0 |
| PA014 | Bearing wear | Oil debris | — | — | — |
| PA015 | Bearing wear | Lubricating oil leakage | — | — | — |
| PA016 | Bearing wear | Power | 0 | 0 | 0 |
| PA017 | Bearing wear | Pressure | 0 | 0 | 0 |
| PA018 | Bearing wear | Speed | 0 | 0 | 0 |
| PA019 | Bearing wear | Temperature | 0 | 0 | 0 |
| PA020 | Bearing wear | Vibration | 0 | 0 | 0 |
| PA021 | Impeller damage | Coast-down time | — | — | — |
| PA022 | Impeller damage | Process fluid leakage | 0 | 0 | 0 |
| PA023 | Impeller damage | Length | 0 | 0 | 0 |
| PA024 | Impeller damage | Oil debris | — | — | — |
| PA025 | Impeller damage | Lubricating oil leakage | — | — | — |
| PA026 | Impeller damage | Power | 0 | 0 | 6 |
| PA027 | Impeller damage | Pressure | 0 | 0 | 3 |
| PA028 | Impeller damage | Speed | 0 | 0 | 0 |
| PA029 | Impeller damage | Temperature | 0 | 0 | 0 |
| PA030 | Impeller damage | Vibration | 0 | 0 | 0 |
| PA031 | Seal damage | Coast-down time | — | — | — |
| PA032 | Seal damage | Process fluid leakage | 9 | 9 | 9 |
| PA033 | Seal damage | Length | 0 | 0 | 0 |
| PA034 | Seal damage | Oil debris | — | — | — |
| PA035 | Seal damage | Lubricating oil leakage | — | — | — |
| PA036 | Seal damage | Power | 0 | 0 | 0 |
| PA037 | Seal damage | Pressure | 0 | 0 | 0 |
| PA038 | Seal damage | Speed | 0 | 0 | 0 |
| PA039 | Seal damage | Temperature | 0 | 0 | 0 |
| PA040 | Seal damage | Vibration | — | — | — |
| PA041 | Impeller eccentricity | Coast-down time | — | — | — |
| PA042 | Impeller eccentricity | Process fluid leakage | 0 | 0 | 0 |
| PA043 | Impeller eccentricity | Length | 0 | 0 | 0 |
| PA044 | Impeller eccentricity | Oil debris | — | — | — |
| PA045 | Impeller eccentricity | Lubricating oil leakage | — | — | — |
| PA046 | Impeller eccentricity | Power | 0 | 0 | 0 |
| PA047 | Impeller eccentricity | Pressure | — | — | — |
| PA048 | Impeller eccentricity | Speed | 0 | 0 | 0 |
| PA049 | Impeller eccentricity | Temperature | 0 | 0 | 0 |
| PA050 | Impeller eccentricity | Vibration | 0 | 0 | 0 |
| PA051 | Misalignment | Coast-down time | — | — | — |
| PA052 | Misalignment | Process fluid leakage | 0 | 0 | 0 |
| PA053 | Misalignment | Length | 0 | 0 | 0 |
| PA054 | Misalignment | Oil debris | — | — | — |
| PA055 | Misalignment | Lubricating oil leakage | — | — | — |
| PA056 | Misalignment | Power | 0 | 0 | 0 |
| PA057 | Misalignment | Pressure | 0 | 0 | 0 |
| PA058 | Misalignment | Speed | 0 | 0 | 0 |
| PA059 | Misalignment | Temperature | 0 | 0 | 0 |
| PA060 | Misalignment | Vibration | 0 | 0 | 6 |
| PA061 | Reduced support stiffness | Coast-down time | — | — | — |
| PA062 | Reduced support stiffness | Process fluid leakage | 0 | 0 | 0 |
| PA063 | Reduced support stiffness | Length | 0 | 0 | 0 |
| PA064 | Reduced support stiffness | Oil debris | — | — | — |
| PA065 | Reduced support stiffness | Lubricating oil leakage | — | — | — |
| PA066 | Reduced support stiffness | Power | 0 | 0 | 0 |
| PA067 | Reduced support stiffness | Pressure | 0 | 0 | 0 |
| PA068 | Reduced support stiffness | Speed | 0 | 0 | 0 |
| PA069 | Reduced support stiffness | Temperature | 0 | 0 | 0 |
| PA070 | Reduced support stiffness | Vibration | 0 | 0 | 3 |
| PA071 | Unbalance | Coast-down time | — | — | — |
| PA072 | Unbalance | Process fluid leakage | 0 | 0 | 0 |
| PA073 | Unbalance | Length | 0 | 0 | 0 |
| PA074 | Unbalance | Oil debris | — | — | — |
| PA075 | Unbalance | Lubricating oil leakage | — | — | — |
| PA076 | Unbalance | Power | 0 | 0 | 0 |
| PA077 | Unbalance | Pressure | 0 | 0 | 0 |
| PA078 | Unbalance | Speed | 0 | 0 | 0 |
| PA079 | Unbalance | Temperature | 0 | 0 | 0 |
| PA080 | Unbalance | Vibration | 0 | 3 | 9 |
