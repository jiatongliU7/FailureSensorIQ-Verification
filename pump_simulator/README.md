# Centrifugal pump simulator V8

The [FailureSensorIQ benchmark](https://arxiv.org/abs/2506.03278) supplies the fault–sensor claims. Compare a healthy reference pump with a fault case under matched operating conditions. The [mapping](protocol/V8-S1-v1.3/capability_matrix_80.json) pairs eight faults with ten sensor classes, including 36 positive and 44 negative benchmark labels. These labels are hypotheses to check.

**Validation scope.** The model uses demonstration parameters (`realPumpValidated=false`). The [acceptance record](CASE_ACCEPTANCE.md) covers two nominal OP05 cases. The [MCP service](../pump_mcp/README.md) provides a separate archive of evaluated cases. For a comparison without MATLAB, run the [saved example](../workflow/RUNBOOK.md#offline-integration-with-actual-archived-measurements).

## Run a healthy coast-down

Start MATLAB in this directory. The recorded environment used macOS and MATLAB R2026b. This example only requires licensed MATLAB.

```matlab
r = quickstart();
disp(r.outputs)
```

The OP06 example solves the healthy release equilibrium with 300 N preload and integrates until speed reaches 5% of its initial value. Two independent checks refine the integration step and storage interval. The reference run reached this point at **15.367802596 s** and took about 7.5 s excluding startup. Each invocation creates a new `results/<run_id>/response.json`.

## Run a paired experiment

Install NumPy and SciPy in the Python environment used by MATLAB. The [workflow environment](../workflow/RUNBOOK.md) includes both. Set `V8_PYTHON` if the default `python3` points elsewhere.

```matlab
addpath('src');
setenv('V8_PYTHON', '/absolute/path/to/venv/bin/python');
healthy = v8_run('examples/case_healthy_OP05.json');
fault = v8_run('examples/case_unbalance_L1_OP05.json');
```

The recorded calls took 990.10 s for the healthy case, including 2.25 s of output recovery, and 1,053.28 s for L1 unbalance. Inspect the saved [healthy](examples/results/case_healthy_OP05.output.json) and [fault](examples/results/case_unbalance_L1_OP05.output.json) features before rerunning. Their waveform previews are too short for spectral analysis.

### Request contract

Each run needs a fresh `run_id` matching `[A-Za-z][A-Za-z0-9_-]{0,63}`. A second argument specifies the response path. Both that file and the run directory must be new. See the [JSON schema](config/input.schema.json) and [request parser](src/v8_request.m).

```json
{"schema_version":"3.0","operation":"case","run_id":"steady_healthy_OP05","fault_type":"healthy","severity":0,"variant":"primary","op":5,"ambient_C":25,"scenario_id":"NOM"}
```

| Schema | Operation | Scope |
|---|---|---|
| 3.0 | `case` | Coupled steady state, formal vibration window and sensor features |
| 2.0 | `healthy` | Quasi-static equilibrium without a structural window |
| 2.0 | `coast` | Quasi-static rundown. Fault cases require L3. |
| 2.0 | `step3_fixture` | Implementation checks with 300 N preload, a short window and three refinement levels |
| 2.0 | `capabilities` | Supply only schema and operation, plus an explicit response path. No solve runs. |

For schema 2.0 runs, specify `op` from 1 to 9, `family` and `level` from 0 to 3. Use `healthy` with level 0. The remaining families appear below. Schema 2.0 uses the fixed 25 °C environment.

Schema 3.0 accepts `healthy`, `bearing_damage`, `bearing_wear`, `damaged_impeller`, `damaged_seals`, `eccentric_impeller`, `misalignment`, `mounting_fault` and `unbalance`. Use severity 0 for healthy and 1–3 for faults. Choose `primary` or a registered seal (`face_opening`, `wear_ring`) or alignment (`parallel_only`, `angular_only`) variant. Ambient temperature may be 15, 25 or 35 °C. Inlet temperature stays at 25 °C. Use the nominal scenario or a complete PB01–PB44 row. Arbitrary overrides are rejected.

## Interpret a response

Generated descriptions use English. Preserve the exact codes in `coverage_class`, `path_status`, the coverage and guard labels, and other decision fields. The [English descriptions](config/case_path_descriptions.en.json) are keyed by claim ID and supply display text only. The [registered path map](config/case_path_map80.json) and all frozen protocols remain authoritative.

Check both `execution_status` and `run_status`. For each physical reading in `outputs`, check its unit, path availability, valid range, evidence and parameter source. Missing readings appear as JSON null or MATLAB NaN. Preserve genuine zeros. Raw MAT records and echoed inputs serve audit purposes only.

| Field | Contents |
|---|---|
| `relation_features` | Ten fault-specific paths or all 80 healthy baseline requirements. Check readiness per feature. |
| `steady_state.values` | Speed, flow, head, flange pressures, power, temperatures and viscosity |
| `waveforms.acceleration` | Housing X/Y, 0.5–10,000 Hz, at least 25.6 kSa/s. Z remains null. |
| `waveforms.displacement` | Relative X/Y displacement and axial rotor position, 0–400 Hz at 1 kSa/s |
| `slow_variables` | Empty. The solver does not repeat steady values to fabricate a time series. |
| `phase_timings` | Initialization, integration, balance, postprocessing, storage and overhead. Internal wall time ends before response serialization. |

The [steady-state registration](config/case_steady_REGISTRATION.en.md) specifies a whole-revolution window of at least five seconds with three refinement levels. The solver iterates speed, flow, temperature, viscosity and mean SKF friction to equilibrium. It avoids the historical 1,800 s transient. Waveforms contain no added measurement noise.

## Reference model

The hydraulic curves come from 29 digitized points for an EBARA 3D 50-200/11 single-stage pump with a 200 mm impeller. At 2,900 rpm the reference best-efficiency point is approximately 61.5 m³/h at 75% efficiency. The DN65 suction and DN50 discharge flanges differ in elevation by 0.20 m.

- An 11 kW two-pole induction motor with slip drives the pump under open-loop V/f control. The WEG W22 IE3 160M supplies electrical equivalents.
- The pump-side 6308 bearing locates the rotor. The 6208 outer ring can slide axially. The model applies 300 N preload and computes ball-level Hertz contact using the [registered geometry](config/contact_geometry.json).
- Bearing reactions drive SKF friction and heat generation. The thermal network tracks bearing, oil and fluid temperatures. The research configuration uses a 2 L ISO VG 46 oil bath. The commercial pump uses grease.
- Healthy X/Y support stiffness totals 100/125 MN/m. Residual unbalance is G2.5 at 98.7858 g·mm and phase zero. Modal and geometry checks apply to each case.

The nominal Hertz coefficients for the 6308 and 6208 are approximately 1.28×10¹⁰ and 1.14×10¹⁰ N/m^1.5. The model uses JTEKT/Koyo geometry, an NSK reference for steel modulus and the method in NASA TM-81691. The groove curvature ratio of 0.52 and the damping coefficient of 4×10⁴ N·s/m^1.5 are demonstration values.

In a coupled case, bearing loads affect friction, motor slip, heat and oil viscosity. These feed back into shaft speed and the hydraulic operating point. The structural window provides dynamic loads. Quasi-static coast-down excludes this window.

### Operating points

The system head is `8 + K Q²` with flow in m³/s and K in s²/m⁵. The design flow ratios of 1.10, 1.00 and 0.80 apply near 300 rad/s with 2.5% slip. Recalculate the speed-scaled best-efficiency point at other speeds.

| Synchronous speed | K = 100,000 | K = 130,000 | K = 225,000 |
|---|---|---|---|
| 240 rad/s | OP01 | OP02 | OP03 |
| 270 rad/s | OP04 | OP05 | OP06 |
| 300 rad/s | OP07 | OP08 | OP09 |

### Registered fault levels

See the [fault registry](config/fault_registration.json) and [injection code](src/s3_config.m). These are prescribed inputs with limited calibration evidence.

| Family | Quantity | L1 / L2 / L3 |
|---|---|---|
| `outer_defect` | 6308 outer-race defect width | 0.1778 / 0.3556 / 0.5334 mm |
| `bearing_wear` | One-sided radial clearance increment | 7.5 / 10 / 15 µm |
| `blade` | Single-blade tip loss, at most 4% of radius | 1 / 2 / 4 mm |
| `face` | Seal gap, healthy 0.5 µm | 1.5 / 3 / 6 µm |
| `eccentric` | Impeller center offset | 15 / 37.5 / 75 µm |
| `parallel` | Coupling offset | 70 / 140 / 280 µm |
| `mounting` | X stiffness reduction at both supports | 25 / 50 / 75% |
| `unbalance` | Total unbalance at G6.3 / G16 / G40 | 248.940 / 632.229 / 1580.573 g·mm |
| `ring` (variant) | Wear-ring clearance, healthy 0.15 mm | 0.20 / 0.30 / 0.45 mm |
| `angular` (variant) | Angular misalignment | 0.7 / 1.4 / 2.8 mrad |

Unbalance uses a 12 kg rotor and a 2,900 rpm reference. Use `U [kg·m] = m [kg] * G [mm/s] * 1e-3 / omega_ref [rad/s]` with `omega_ref = 2900 × 2π / 60`. The registered total replaces the healthy residual and stays fixed across operating points.

## Detection protocol

The [frozen rules](protocol/V8-S1-v1.3/DECISION_RULES.md) and [TIME amendment](protocol/V8-S1-v1.4-TIME/README.md) govern the original screening design. The amendment followed nominal coast-down acceptance and preceded TIME screening. A single case cannot produce the full relation verdict.

1. Divide the absolute paired change by the same-instrument threshold. Fall back to absolute accuracy if repeatability is unavailable. Report both thresholds. Numerical error must stay within 10% of the primary threshold and any tighter budget.
2. Require every mandatory sensitivity row and both valid paired runs. A ratio interval wholly above one indicates detection, wholly below one indicates no detection, and contact with one leaves the result unresolved.
3. At L3 and 25 °C, require at least three valid conditions. A strict majority of reliable detections yields `DETECTABLE`. Unanimous reliable non-detection yields `NOT_DETECTABLE`. Otherwise report `INCONCLUSIVE`.
4. Compare the result with the benchmark label. Detection supports a positive label and contradicts a negative label within the stated domain. Missing paths and mechanism proxies remain inconclusive. Report the eight definition-dependent length cells separately from the other 72 and keep the two variants outside the denominator.

Screen 40 parameters at OP05 using PB44 plus nominal. Combine each output class’s top three parameters. Use OA16 plus nominal for 1–15 selected parameters and OA32 plus nominal for 16–31. Stop above 31. A required failure blocks that class. L1/L2 runs are descriptive. A missing or contradictory required temperature check at 15 or 35 °C prevents a robust conclusion. Discrete designs may underestimate uncertainty.

## Limits

- Thresholds represent paired instrument detectability under controlled conditions. They exclude normal plant variability.
- Z-axis housing acceleration remains unavailable. The assumed cross-axis bound uses the larger absolute X/Y feature. Misalignment and unbalance can violate that assumption.
- Oil leakage and debris lack modeled paths. Rotor axial position cannot substitute for housing Z acceleration.
- Only OP03, OP06 and OP09 qualify for nominal coast-down. TIME screens PA021 separately at OP06. PA031 models film friction only. The other six paths are missing. Both runs must reach 5% speed.
- At OP09 the healthy oil temperature rise is about 39.8 K, slightly above the study’s API 610 reference of about 39 K. The 400 N candidate gives about 42 K. The L3 outer-race residual of 1.118 × 10⁻⁵ N exceeds the original 10⁻⁵ N budget. This documented exception does not relax feature checks.
- CWRU evidence concerns the registered 6205 test-rig frequency pattern only. It cannot establish vibration amplitudes or whole-pump validity.

## Batch execution

Run from this directory with MATLAB on PATH. Use a unique request and output path for every task. The Python example handles all numerical operations.

```sh
matlab -batch "addpath('src'); r=v8_run('examples/healthy.json','results/out.json'); assert(strcmp(r.execution_status,'FINISHED') && strcmp(r.run_status,'SUCCESS'),r.reason)"
```

```python
import json
import pathlib
import re
import subprocess

def run_case(request: dict, package_dir: str, workdir: str,
             matlab_executable: str = "matlab") -> dict:
    root = pathlib.Path(package_dir).resolve()
    work = pathlib.Path(workdir).resolve()
    run_id = request.get("run_id", "")
    if not isinstance(run_id, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}", run_id):
        raise ValueError("Invalid run_id")
    if not (root / "src" / "v8_run.m").is_file():
        raise FileNotFoundError("package_dir must be the runtime package root")
    work.mkdir(parents=True, exist_ok=True)
    req = work / f"{run_id}.json"
    out = work / f"{run_id}_response.json"
    if out.exists() or (root / "results" / run_id).exists():
        raise FileExistsError("Use a fresh run_id and response path")
    with req.open("x", encoding="utf-8") as stream:
        json.dump(request, stream, ensure_ascii=False, allow_nan=False)
    def matlab_string(path):
        return "'" + str(path).replace("'", "''") + "'"
    cmd = ("addpath('src'); v8_run(" + matlab_string(req) + "," +
           matlab_string(out) + ");")
    subprocess.run([matlab_executable, "-batch", cmd], cwd=root, check=True)
    result = json.loads(out.read_text(encoding="utf-8"))
    if result.get("execution_status") != "FINISHED" or result.get("run_status") != "SUCCESS":
        raise RuntimeError(f"{result.get('run_status')}: {result.get('reason')}; receipt: {out}")
    return result
```

### Historical timings and output selection

The original serial measurements used MATLAB R2026b on macOS. They exclude MATLAB startup and cover different stages. Library thread counts were unverified.

| Workload | Elapsed time | Measurement boundary |
|---|---|---|
| Valid quasi-static coast | 1.235–2.108 s | Excludes initial equilibrium and two refinements. The complete quickstart took about 7.5 s. |
| Healthy structural window, fine grid | 89.43–90.88 s | Two samples, including 58.76–60.03 s of integration, 24.40–24.53 s of postprocessing and file writes |
| Healthy coupled acceptance | 314.36 s | Previous layout with the same core, including equilibrium, repeated windows, refinements and guards |
| Wear, eccentricity, angular misalignment | 297.56 / 297.90 / 296.68 s | Median of four per family with equilibrium and three refinement levels |
| Blade loss and seal opening | 383.23 / 389.25 s | Median of four complete checks per family |
| Outer race | 1630.24–1634.94 s (27.17–27.25 min) | Equilibrium only for two corrected cases |
| OP09 L3 wear ring | 414.98 s | Includes three refinement levels. See [Stage 3](reports/STEP3.md). |

Retain the full numerical error checks when estimating costs. For training, select valid output features and keep paired cases and related scenarios together when splitting data. Schema 2.0 uses `fluid_temperature_C` for healthy and coast runs and `liquid_temperature_C` for fixtures. Fixture motion features describe a 1 s diagnostic window. Schema 3.0 provides the paired-study inputs from the converged steady state and at least 5 s of complete turns, including `outputs.pressure.flange_difference_mean_Pa` and vibration envelope features.

## Tests and provenance

```matlab
addpath('src','tests');
test_contract();
test_healthy();
test_case_contract();
test_coast_failure_status();
```

```sh
python3 -B -m unittest discover -s tests -p 'test_*.py' -v
```

The checks cover interfaces, healthy regression, waveform conversion and package integrity. See the English [hydraulic](reports/STEP1.html), [structural](reports/STEP2.html), [fault](reports/STEP3.md) and [coast-down](reports/COAST.md) reports. The three protocol directories are immutable snapshots with individual SHA-256 manifests. Preserve their original files and review third-party redistribution terms. Full historical trajectories and raw CWRU signals are outside this package.
