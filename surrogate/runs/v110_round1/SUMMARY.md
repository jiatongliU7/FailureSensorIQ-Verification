# Pump surrogate evaluation, round 1 (v1.10)

**Linear interpolation had the lowest mean error for all seven sensor classes.** The multilayer perceptron (MLP) made faster predictions.

This evaluation used 225 completed steady-state cases, including 27 healthy references. We excluded coast-down and cancelled cases. We ran one fixed hyperparameter grid with five random seeds. The splits, metrics and thresholds stayed fixed throughout testing. The original simulations and frozen files were unchanged.

## Error by sensor

Lower normalized root mean squared error (NRMSE) is better. Each feature's error is divided by the root mean square (RMS) of its changes in the training partition. A score of 0.1 therefore indicates an error of about 10% of that training scale.

The table combines nine folds, each holding out one entire operating point. The MLP column shows the mean and sample standard deviation across five seeds. Deterministic interpolation has a standard deviation of 0. For length and vibration, we scored each physical feature separately and averaged the scores with equal weights.

| Output | Interpolation NRMSE | MLP NRMSE (mean ± SD) | Lower error |
| --- | ---: | ---: | --- |
| Process fluid leakage | 0.0218 | 0.0861 ± 0.0077 | Interpolation |
| Length (separate features) | 0.0441 | 0.0630 ± 0.0061 | Interpolation |
| Power | 0.0210 | 0.0740 ± 0.0060 | Interpolation |
| Pressure | 0.0257 | 0.0840 ± 0.0056 | Interpolation |
| Speed | 0.0177 | 0.0677 ± 0.0060 | Interpolation |
| Temperature | 0.4104 | 0.4177 ± 0.0482 | Interpolation |
| Vibration (acceleration) | 0.0288 | 0.0769 ± 0.0071 | Interpolation |

Across the 54 fault–sensor pairs, the MLP had a lower mean error on 4 pairs and a higher mean error on 50. These counts alone do not establish statistical significance.

## Overall error and verdict agreement

Linear interpolation scored **0.0814** on macro NRMSE and matched **99.55%** of simulation verdicts. The MLP scored **0.1242 ± 0.0081** and matched **88.96% ± 0.50 percentage points**.

**Agreement depends on the archived instrument thresholds and numerical error bounds.** It does not establish detection accuracy at new operating points or quantify model uncertainty. For PA010, the verdict uses the minimum effect ratio r across three harmonics of the ball pass frequency of the outer race (BPFO). Scores exclude healthy cases, whose changes are zero by definition. Missing outputs remain missing.

The simulation classified 117 responses as detectable, 1,215 as undetectable and 0 as borderline. Always predicting “undetectable” would give 91.22% agreement. Both false alarms and missed detections matter when interpreting this score. With no borderline examples, recall for that class is undefined.

## Timing

- Linear interpolation took 263.76 ± 0.00 µs per prediction.
- The MLP took 14.20 ± 0.09 µs per prediction.
- Median simulation time was 3,457.4 seconds per steady case and 3,455.0 seconds when excluding outer-race defects.

We measured inference on an Apple M5 Pro with 64 GB of memory. The MLP ran in single-threaded PyTorch on the CPU using float32, with float64 input and output scaling. NumPy and SciPy used float64 for interpolation. We used batch size 1, 100 warm-up calls and 1,000 timed calls per operating point and seed. We averaged over operating points first, then summarized across seeds. Training used the full partition as one batch, 0 warm-up steps and five seeds.

The MATLAB times come from one successful archived attempt per case on a shared cloud machine. The original records lack complete hardware, data type and warm-up information, so these timings cannot establish a speedup on identical hardware.

## Scope and next steps

Round 1 contained only L3 faults. It could not assess predictions at L1 or L2. Outer-race defects remain limited to L3. Support faults near resonance are outside scope. All v1.10 support cases passed the original 20% modal clearance check. The evaluation excluded the near-resonance V9-B cases. Holding out a grid corner requires linear extrapolation. Accuracy outside the grid or for simultaneous faults is unverified.

The planned extension was to add the 126 new cases to the input configuration and repeat the evaluation in a separate output directory to enable split B.

Split B was unavailable in this round because the required 126 L1/L2 records had yet to arrive. The steady-state targets exclude oil debris, lubricating oil leakage and coast-down time. Some fault–sensor pairs also lack a modeled response.

## Verification

Replaying the archived rules reproduced all 1,332 eligible verdicts. All registered input hashes remained unchanged. The selection lock file (SELECTION_LOCK.json) was written before test evaluation.

[Round 2 and side-by-side results](../v111_round2/SUMMARY.md) · [Evaluation guide](../../README.md)
