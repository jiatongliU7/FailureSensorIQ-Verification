# Pump surrogate evaluation

[Round 1](runs/v110_round1/SUMMARY.md) · [Round 2](runs/v111_round2/SUMMARY.md) · [Both rounds](runs/v111_round2/round_comparison.csv) · [25 °C counts](runs/v111_round2/detection_counts_25C.csv)

This package evaluates changes in seven sensor classes relative to the healthy pump at the same operating point and temperature. The simulation uses **v1.10 parameters**. The second round adds 126 L1/L2 cases for seven faults. The [local MCP service](../pump_mcp/README.md) looks up records first and uses piecewise linear interpolation for supported off-grid requests. Interpolation had the lowest mean macro NRMSE on both splits.

## Offline tests

Run the following from the repository root. Install the two sets of dependencies in separate environments because the recorded PyArrow patch versions differ. The evaluation environment uses Python 3.14, the service uses Python 3.12. Dependency installation needs a package index or local wheels. Tests run offline and require neither W&B login nor MATLAB.

```sh
python3.14 -m venv surrogate/.venv
surrogate/.venv/bin/python -m pip install -r surrogate/requirements.txt
surrogate/.venv/bin/python -B -m unittest discover -s surrogate/tests -v

python3.12 -m venv pump_mcp/.venv
pump_mcp/.venv/bin/python -m pip install -r pump_mcp/requirements.txt
pump_mcp/.venv/bin/python -B -m unittest discover -s pump_mcp/tests -v
```

The tests read the bundled Parquet file and existing operating-point and severity registries under `pump_simulator/protocol/V8-S1-v1.0/`. They check partitions, healthy references, replay of threshold decisions, the flat CSV adapter and all 80 count rows. Testing does not retrain networks. The repository copy uses the archived Parquet measurements and elapsed case time instead of separate workstation exports. Unavailable stage timings stay empty.

## Evaluation protocol

- Round 1 selects 225 complete steady cases. Round 2 selects 351. Both use the same 27 healthy cases. Coast and cancelled records stay outside evaluation. Healthy changes are zero by definition and do not count toward the headline scores.
- A holds out each entire operating point. Its validation point is four positions ahead, wrapping at OP09. An omitted grid corner requires extrapolation for this benchmark. The deployed service rejects requests beyond the complete grid.
- B is primary in round 2. Hold out all 63 L2 cases at 25 °C. Select on OP05 from the development pool of L1, L3 and healthy cases. Refit on that whole pool. Outer-race defects only have L3.
- Inputs are fault indicators including healthy, physical severity divided by fault-specific L3, synchronous angular speed, resistance and ambient temperature. Vibration uses m/s². Oil debris, oil leakage and coast time have no steady targets. Missing paths remain null.
- Fit the original two-layer MLP and a residual correction, each with and without signed log transforms. Residual targets come from leaving whole OPs out within the fit partition. A signed log is enabled when nonzero magnitudes span at least 100× from P05 to P95. Invert it before scoring. Validation selects from the fixed four-point grid with five seeds before test evaluation.
- Normalize each feature RMSE by the training RMS of signed changes. Average equally within sensor and then across sensors. Decision agreement uses archived thresholds and numerical error bounds. It does not establish real-device detection accuracy. The formal 80 relations remain unchanged. Exclude near-resonance support cases, outer-race severity extrapolation and joint faults.

## Optional local reproduction

Results under `runs/` are the historical summaries. With the evaluation environment active, the following commands create separate local runs. Use a fresh output directory. Remote tracking is off by default.

```sh
cd surrogate
python run.py --out local_runs/v110_round1
python report.py local_runs/v110_round1
python round2/experiment.py
python round2/tables.py
python round2/report.py
```

The archived [first-round](runs/v110_round1/metrics.csv) and [second-round](runs/v111_round2/metrics.csv) tables include the grouped scores. The split populations differ between rounds. Seed variation describes training variability. Timing depends on the local backend. The repository omits checkpoints, intermediate predictions, raw simulation files and tracking caches.
