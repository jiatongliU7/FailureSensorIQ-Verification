# Pump lookup interface

Model `V8-S1-v1.10-GCP-ENVFIX`; cases `MCP-V1.10-DATA-v0.3`; service `PUMP-MCP-SERVICE-v0.5`; relations `FSIQ-V1.10-RELATIONS-v1.0`. Local stdio only; no simulation, network or MATLAB execution.

**Relations.** `get_relation_verdict(fault, sensor, model_version=...)` takes exact original FailureSensorIQ names and returns one row from `data/relation_results.json`. It includes claim ID, source label, new conditional conclusion, source-label agreement, old majority result, detectable OPs, actual fault/healthy speed and flow, nine-OP r statistics, coverage, physical explanation, limitations and versions. See `output.schema.json` (`$defs.relation`), `RELATION_FIELDS.json` and `../data/RELATIONS_README.md`.

**Cases.** `get_sensor_response` requires `fault_type`, `severity`, `op`, `ambient_C`, `experiment`; `sensors` and `model_version` are optional. Fault enums: `healthy`, `bearing_damage`, `bearing_wear`, `damaged_impeller`, `damaged_seals`, `eccentric_impeller`, `misalignment`, `mounting_fault`, `unbalance`. Steady faults use L3 at OP01–OP09 and 15/25/35 C; healthy is level 0. Eighteen outer-race environment cases are cancelled. Coast uses healthy and impeller damage L1/L2/L3 at OP03/06/09, 25 C. `sensor_responses.parquet` is the exact availability list; missing combinations return `NOT_AVAILABLE`, without interpolation.

`run_simulation` accepts the same inputs with optional `mode="lookup_only"`. Execution modes are rejected. Historical selected attempts took about 51–68 minutes for ordinary steady cases, 12.5–14.1 hours for outer-race cases and 18–26 seconds for coast cases. These exclude queue/retries and reflect the historical shared machine, not a promise of future runtime. The lookup service does not incur simulation time. Future computation needs a separately approved asynchronous interface and budget policy.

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

Each measurement specifies feature, location, unit, value, healthy value, signed/absolute change, threshold, r, numerical errors, readiness and provenance. `FIELD_DICTIONARY.json` defines every field. PA010 requires three BPFO harmonics and uses their minimum r. Qualified bounds strictly above 1 mean detectable; below 1 mean not detectable; touching/crossing 1 means inconclusive. These are numerical-error bounds, not confidence intervals.

**Recovery and scope.** All 225 completed steady responses are available after receipt/hash verification of the recovered 134. Values were not reconstructed from deltas. Twelve coast records remain descriptive and eighteen cancelled cases remain empty. Unsupported outputs are null, never zero-filled. The relation rule is explicitly post-hoc; case verdicts and paired metrics are unchanged. `relation_assessment` is a separate L3/25 C reference with `case_in_scope`. Dataset agreement is not real-pump validation. PA009 remains inconclusive. Missing operating variability, length definitions and ongoing V9-B vibration reassessment remain limitations. No V9-B or 2070 rpm experiment results are imported.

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
