# Pump sensor interface

Model `V8-S1-v1.10-GCP-ENVFIX`; cases `MCP-V1.10-DATA-v0.3`; additional cases `MCP-SEV-v0.4`, service `PUMP-MCP-SERVICE-v0.6`; relations `FSIQ-V1.10-RELATIONS-v1.0`. Local stdio only; no simulation, network or MATLAB execution.

**Relations.** `get_relation_verdict(fault, sensor, model_version=...)` takes exact original FailureSensorIQ names and returns one row from `data/relation_results.json`. It includes claim ID, source label, new conditional conclusion, source-label agreement, old majority result, detectable OPs, actual fault/healthy speed and flow, nine-OP r statistics, coverage, physical explanation, limitations and versions. See `output.schema.json` (`$defs.relation`), `RELATION_FIELDS.json` and `../data/RELATIONS_README.md`.

**Cases.** Supply `fault_type`, `ambient_C` and `experiment`. Choose `op` or both `synchronous_setting_rad_s` and `K_total`. For severity use either `severity` (integer levels or in-between, e.g. 1.5) or `severity_ratio` (physical severity / fault-specific L3). A fractional level is linearly mapped between adjacent registered physical values. Healthy uses 0. Model version defaults to v1.10. The optional `sensors` list filters the response.

**Priority.** An exact registered case, including a cancelled case, has `source=lookup` and retains its original status and missing values. At 25 °C the service has L1/L2/L3 for seven faults across OP01–09 and L3 only for the outer race. The new L1/L2 cases are descriptive. The formal 80 relations remain L3 references. The original 255 rows and both versions of the relation verdicts are preserved.

**Estimates.** A missing in-domain steady input returns `status=ESTIMATED`, `case=null` and `estimate.sensors[name].signed_delta` in the archived unit. `source=interpolation` identifies the primary-split winner. No neural estimator is active. The offline implementation uses the original triangulation with the full available node set after evaluation, then physical severity and temperature interpolation. A healthy-minus-itself response is the exact zero anchor for available heads. Unavailable paths stay null. Estimates provide no absolute values, probabilities, thresholds, verdicts, numerical bounds or case IDs. The score of the chosen method does not independently validate this serving grid.

The bounds are 240–300 rad/s and K 100000–225000 s²/m⁵. At 25 °C the seven ordinary faults range from L1 to L3. Between 15 and 35 °C the lower permitted physical ratio is L1/L3 + (1 − L1/L3) × |T − 25| / 10. At 15 and 35 °C only L3 is covered. Intermediate temperatures are unvalidated. Outer-race estimates are limited to L3 and 25 °C. Coast experiments are exact-only. A refusal returns `NOT_APPLICABLE` or `OUT_OF_RANGE` with an explanation and null source. Invalid schema inputs return a tool error.

**Support clearance.** The corrected L3 review covers 27 cases. Exact L3 records and interpolation anchors must clear 20%. The additional screen uses the smallest reviewed L3 frequency and twice synchronous speed. It does not establish a new eigenfrequency. Separate corrected L1/L2 frequencies were unavailable. For a known clearance, supply `support_modal_gap_percent` as the smaller relative 1×/2× gap in percent. Values below 20 suppress even exact results. A supplied number cannot override a failing stored guard. Do not use near resonance, with other support parameters or V9-B.

`run_simulation` accepts only the discrete keys and optional `mode="lookup_only"`. It never estimates or starts computation. For an off-grid example call `get_sensor_response(fault_type="unbalance", severity=1.5, op="OP05", ambient_C=25, experiment="steady", sensors=["vibration"])`.

| Output | Meaning / unit |
|---|---|
| `coast_down_time` | Descriptive t5, s; formal TIME not ready |
| `fluid_leakage` | External process-fluid leakage, mL/min |
| `length_measurement` | Registered relative radial/axial displacement, µm; fault-dependent definition |
| `oil_debris` | Concentration, mg/L; unimplemented |
| `oil_leakage` | External oil leakage, mL/min; unimplemented |
| `power` | Shaft power, W |
| `pressure` | Registered pressure/vacuum, Pa |
| `speed` | Actual shaft speed, rpm |
| `temperature` | Bearing primary / fluid auxiliary, °C |
| `vibration` | Registered housing RMS/order/envelope acceleration, m/s² |

Each archived measurement specifies feature, location, unit, value, healthy value, signed/absolute change, threshold, r, numerical errors, readiness and provenance. `FIELD_DICTIONARY.json` defines every field. PA010 requires three BPFO harmonics and uses their minimum r. Qualified bounds strictly above 1 mean detectable; below 1 mean not detectable; touching/crossing 1 means inconclusive. These are numerical-error bounds, not confidence intervals.

**Recovery and scope.** The original 225 steady cases and 126 new cases are available. Values were not reconstructed from deltas. Twelve coast records remain descriptive and eighteen cancelled cases remain empty. Unsupported outputs are null, never zero-filled. The relation rule is explicitly post-hoc; case verdicts and paired metrics are unchanged. `relation_assessment` is a separate L3/25 C reference with `case_in_scope`. Dataset agreement is not real-pump validation. PA009 remains inconclusive. Missing operating variability, length definitions and ongoing V9-B vibration reassessment remain limitations. No V9-B or 2070 rpm experiment results are imported.

## Operating-point settings

| OP | Synchronous setting (rad/s) | Network resistance (s²/m⁵) | Static head (m) |
|---|---:|---:|---:|
| OP01 | 240 | 100000 | 8.0 |
| OP02 | 240 | 130000 | 8.0 |
| OP03 | 240 | 225000 | 8.0 |
| OP04 | 270 | 100000 | 8.0 |
| OP05 | 270 | 130000 | 8.0 |
| OP06 | 270 | 225000 | 8.0 |
| OP07 | 300 | 100000 | 8.0 |
| OP08 | 300 | 130000 | 8.0 |
| OP09 | 300 | 225000 | 8.0 |

Synchronous setting is not actual shaft speed. Use the returned speed features and relation range columns for actual rpm. Tool inputs are defined only in `../tools.json`; the full output schema is `output.schema.json`. Its `$defs.case` describes a complete Parquet row, `$defs.case_output` a case-tool response (with optional sensor selection), and `$defs.relation` a relation-tool response. All schema references resolve within that file.

## Real archived examples

```json
{"name":"get_sensor_response","arguments":{"fault_type":"unbalance","severity":3,"op":"OP05","ambient_C":25,"experiment":"steady","sensors":["vibration"]}}
```

Returns case `Pa6f4310bd63eb8062d73df08`, vibration `r = 1.5158272829045412` and `simulation_executed = false`. Using `run_simulation` with the same arguments returns the same lookup response.

```json
{"name":"get_relation_verdict","arguments":{"fault":"damaged impeller","sensor":"pressure or vacuum"}}
```

Returns PA027, conditional support at OP06/OP08/OP09, with the old `NOT_DETECTABLE` result retained. The tests exercise all three tools through the official SDK's local stdio transport.
