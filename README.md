# FailureSensorIQ-Verification

Literature-Grounded and Physics-Based Verification of Industrial Failure-Sensor Relationships

We verify claimed relationships among industrial **assets**, **failure modes**, and **sensors** with two complementary modules:

1. **Literature agent** — retrieve papers, extract traceable evidence, and (when asked) return `SUPPORTED`, `REFUTED`, or `INCONCLUSIVE`.
2. **Physics simulator** — currently centered on a **centrifugal pump** model (with power transformers as a parallel track) that compares healthy vs fault behavior under stated operating conditions.

Our preferred coupling is:

- the literature agent supplies **simulation-ready knowledge** (parameter values or ranges, units, applicable conditions, mechanism notes, source passages, and unresolved gaps);
- the **simulator** produces the conditioned physical outcome used to support, leave open, or narrowly counter a failure–sensor relation.

Asking the literature agent alone for a final industrial verdict is often unreliable (many pump relations come back `INCONCLUSIVE`). In that setting we treat literature as a **supplement** to simulation rather than the sole judge. Using literature to configure a model and then simulating is a **hybrid** workflow: those two steps are not fully independent proofs of the same relation.

This work complements the public [FailureSensorIQ](https://github.com/IBM/FailureSensorIQ) benchmark (NeurIPS 2025 Datasets & Benchmarks), which probes LLM knowledge of ISO-derived sensor–failure mappings. We focus on **verification**, not on regenerating that MCQA dataset.

> **Current honesty limits.** The literature agent is runnable and we have recorded SciFact and pump simulation pilots. That does **not** mean measured-device validation of the pump model, a finished FailureSensorIQ industrial gold evaluation, or an automated closed loop from paper retrieval into MATLAB. Demo corpora are synthetic. API keys are not in Git. Pump MATLAB coefficients in the recorded re-run are **illustrative**.

---

## Decision workflow

[Adaptive literature retrieval](workflow/evaluations/2026-12-17-wide80/) screened 25 candidates per claim. Body passages reached all 80 claims, but Verify took 3.33 times as long and errors rose from 6 to 16.

[Pump80 paired L4 evaluation](workflow/evaluations/2026-12-17-pump80-l4/) compares serial and optimized Verify on the same GPU. The optimized run took 22m 16s versus 58m 54s (2.65×). All 73 jointly completed decisions agreed across runs.

For a fresh local literature model call plus fast archived pump MCP and joint
judgment, run **`./workflow/auto.sh`**. Requires Python 3.11+ and official Ollama;
the command sets up Python dependencies and downloads the model on first use.
It uses a bundled, limited real-paper excerpt and explicitly model-assessed scope
(no human review). See the [one-command runbook](workflow/RUNBOOK.md#one-command-fresh-literature--fast-simulation)
for inputs, outputs and custom literature configuration.


Use the [decision workflow](workflow/README.md) to combine a literature report with matched healthy and fault simulation outputs. The OP05 example runs directly from the saved simulator outputs.

## Motivation

Condition-based maintenance needs trustworthy links from failure modes to sensors under real operating conditions. Model answers and dataset mappings can still be:

- unsupported by published evidence,
- valid only under unstated conditions, or
- inconsistent with the physics of a given asset.

We keep both sides auditable: citations must resolve to source sentences; simulation claims must state governing physics, interventions, operating conditions, and limits.

---

## Approach

### Module coupling

```text
Failure–sensor relation (asset / fault / sensor / conditions)
        │
        ▼
 Literature agent  ──►  parameters, ranges, units, conditions,
 (retrieve + extract)     mechanism notes, source passages, gaps
        │
        ▼
 Pump / asset simulator  ──►  healthy vs fault time series
 (unified entry + modules)      (or derived sensor quantities)
        │
        ▼
 Conditioned judgment: in-scope support · INCONCLUSIVE · narrow counter-evidence
```

- **Literature agent → simulator:** provide values/ranges, units, conditions, mechanism justification, source passages, and gaps. Keep missing values missing; mark assumptions and run sensitivity analysis. Do not invent a new coupling topology for every relation.
- **Simulator:** accept pump configuration, operating conditions, fault parameters, and model settings; run matched healthy/fault experiments; return sensor-level quantities or intermediates with an explicit conversion.
- **Current handoff:** literature preparation preserves bounded retrieval/extraction and separates its evidence checklist from main’s native `case` schema 3.0. With explicit severity, OP, environment and scenario choices, `simulation_handoff.simulator_input` is directly accepted by the existing JSON interface; an offline `export-simulation` command writes the request alone. Missing choices remain explicit. Physical literature parameters are retained as evidence, never arbitrary overrides. `request_valid` means interface compatibility; `ready_to_simulate` also requires evidence checks. The agent does not launch MATLAB. See the [operator manual](literature_agent/README.md).

A third verification idea—e.g. a VLM that inspects plotted time series and feeds text feedback back into the simulator—is under discussion for the project architecture. It is **not** implemented here yet.

### Literature agent (`literature_agent/`)

Python package **v0.3.0** on `main`.

```text
Precise claim + asset / fault / sensor / conditions
  → deterministic query generation
  → local / arXiv / OpenAlex / Semantic Scholar retrieval
  → deduplicate + BM25 rank
  → optional public PDF full text
  → LLM evidence extraction (chunked)
  → code citation validation (reconstruct quotations from source text)
  → LLM synthesis with conflict retention
  → optional rule-based follow-up search (budgeted)
  → report + evidence cards + simulation handoff fields
```

Design notes:

- Verdicts: `SUPPORTED` / `REFUTED` / `INCONCLUSIVE`. Missing evidence is not refutation.
- Citation checks prove a quotation exists in the supplied text; they do **not** independently prove scientific interpretation.
- Default per-claim budgets: up to **3** search rounds, **8** queries, **10** model-call attempts.
- Runs persist SQLite event traces; REST and MCP can read them.

English workflow: [`literature_agent/workflow.md`](literature_agent/workflow.md).  
English operator manual: [`literature_agent/README.md`](literature_agent/README.md).

### Physics / pump simulator

We are building a **unified centrifugal-pump simulator** aligned with FailureSensorIQ pump mappings.

| Scope | Target |
|---|---|
| Fault classes | 8 — impeller damage, seal damage, impeller eccentricity, bearing damage, bearing wear, installation fault, unbalance, misalignment |
| Sensor / output classes | 10 — speed, pressure/vacuum, power, temperature, vibration, fluid leakage, oil leakage, coast-down time, length measurement, oil debris |
| Positive relations (deduped mapping) | 36 pump relations from FailureSensorIQ accompanying data (mapping counts are not independently verified relations) |
| Modeling style | Component-level simplified physics (not whole-pump 3D CFD/FEA as the starting point); fidelity enough to answer selected relations within stated validation limits |
| Modules | Hydraulics & drive; rotor/bearing dynamics; thermal; seal/leakage; wear & debris — coordinated through one entry point |

Each target output is either a **direct** virtual measurement, a quantity **derived** by an explicit formula/table/small model, or honestly left as a **mechanism proxy** (not enough to claim sensor-relation support). Healthy vs fault runs share pump configuration and external conditions and change only the fault parameters of interest. The first-round factorial suggestion in our requirements (healthy / light / medium / severe × speed × network load) is a project starting point, not a universal standard.

After screening many candidate asset models, we focus simulation effort on **pumps** (simple workflow testbed) and **power transformers** (condition monitoring relevance). Transformer thermal/electrical cases are in progress; their code and device-validated numbers are not published in this Git tree yet. Reported transformer temperature deltas from internal runs still need real-data checks.

#### Current V8 runtime

The accepted runtime is in [`pump_simulator/`](pump_simulator/), with a MATLAB quickstart and a versioned JSON `case` interface. `case` balances speed, flow, temperature, viscosity and friction at joint steady state, then returns actual formal-window vibration/displacement waveforms; it does not fabricate a slow-variable time series or run the historical 1800 s pilot. Ten output classes carry trust metadata, and unavailable outputs remain null.

Parameters remain `demo` and `realPumpValidated=false`. Step 5 PB/OA screening and sensor-relation verdicts have not run. Oil leakage/debris and housing Z acceleration remain unmodeled; the Z cross-sensitivity bound is only a design assumption. Existing CWRU evidence stays within its registered bearing-rig frequency scope.

See the [runtime README](pump_simulator/README.md) and [case acceptance report](pump_simulator/CASE_ACCEPTANCE.md). The package preserves the audited delivery snapshot byte for byte, including its pre-publication status note and three frozen protocol directories; this PR publishes that snapshot.

#### Historical MATLAB pump re-run (2026-10-30)

- MATLAB R2026b (`26.2.0.3386108`), macOS ARM, base `ode45`, **1800 s** per case.
- Explicit log disclaimer: *“Model coefficients are illustrative; no measured-device validation. Inputs include prescribed fault parameters, not agent observations.”*
- Numerical / archive checks passed; that is **not** real-device validation.

**Baseline (5 cases):** `healthy`, `impeller_loss`, `bearing_friction`, `combined_fault`, `healthy_speed_reduction`.

**NPSH / cavitation (7 cases):** healthy and impeller-loss references, low-pressure without cavitation loss, mild/severe NPSH deficit, plus interventions (speed reduction or pressure recovery).

Under those illustrative settings, examples include impeller loss cutting final flow by about **16%**, a healthy **10%** speed-command reduction cutting flow by about **13%**, and severe NPSH deficit producing cavitation head loss on the order of **19%**. Operating conditions matter: the same relation can look different when speed or suction pressure changes.

The figures above describe the historical 2026-10-30 pilot, not the current V8 runtime. The compact current runtime is in `pump_simulator/`; historical result archives and raw external datasets are not included.

---

## Simulation post-processing benchmarks

[Parallel signal processing](simulation_optimization/README.md) benchmarks 57 pump cases on an eight-vCPU GCP VM. Median four-channel acceleration processing time fell from 19.39 s to 5.21 s (3.72×). The [results](simulation_optimization/results/REPORT.md) cover post-processing, with solver timing replay reported separately.

## Repository layout

```text
FailureSensorIQ-Verification/
├── README.md                 ← this file
├── simulation_optimization/  ← Python benchmarks, validation and measured results
├── pump_simulator/           ← accepted V8 runtime, examples, tests and frozen protocols
└── literature_agent/         ← literature verification prototype
    ├── literature_agent/     ← Python package
    ├── examples/             ← configs, demo corpus, sample claims
    ├── docs/                 ← OpenAPI, validation notes, reporting diagrams
    ├── experiments/          ← packaged SciFact development pilot (2026-10-29)
    ├── tests/
    ├── workflow.md           ← English workflow
    ├── dataflow-note.en.md   ← English data-flow walkthrough (SciFact examples)
    └── README.md             ← full operator manual (English)
```

---

## Quick start (literature agent)

Requires **Python 3.11+**.

```bash
cd literature_agent
python3.11 -m venv .venv
.venv/bin/python -m pip install -e '.[all]'   # PDF + MCP extras; core also runs with stdlib only
.venv/bin/python -m literature_agent --config examples/config.local.json doctor
.venv/bin/python -m unittest discover -s tests -v
```

Retrieval-only dry run (no model calls; verdict is forced `INCONCLUSIVE`):

```bash
.venv/bin/python -m literature_agent --config examples/config.local.json verify \
  'A broken rotor bar is associated with stator current spectral sidebands at fixed load.' \
  --asset 'induction motor' --fault 'broken rotor bar' \
  --sensor 'stator current' --conditions 'fixed load' --dry-run
```

Results go under the config’s `data_dir` (SQLite, JSON, Markdown). Relative paths in configs resolve relative to the **config file’s directory**.

### Commands

| Command | Purpose |
|---|---|
| `verify` | Verify one claim |
| `search` | Search configured literature sources |
| `batch` / `evaluate` | JSONL batch verification / gold evaluation |
| `ingest` | Import a local PDF/text into a new corpus JSONL |
| `serve` | Local REST API (default `127.0.0.1:8765`) |
| `mcp` | stdio MCP tools |
| `trace` / `doctor` | Read a run’s events / check local config |

Environment variables (export in the shell; `.env` is **not** auto-loaded): [`literature_agent/.env.example`](literature_agent/.env.example). Typical keys: `LIT_MODEL_API_KEY`, `LIT_API_TOKEN`, `OPENALEX_API_KEY`, `SEMANTIC_SCHOLAR_API_KEY`.

Model backends: `none` (dry-run / retrieval-only), local **Ollama**, or any **OpenAI-compatible** Chat Completions endpoint. Example configs: `literature_agent/examples/`.

REST contract: [`literature_agent/docs/openapi.json`](literature_agent/docs/openapi.json).

### SciFact development pilot

Packaged snapshot: [`literature_agent/experiments/scifact_pilot_2026-10-29/`](literature_agent/experiments/scifact_pilot_2026-10-29/).

- 12 SciFact **train** claims × 4 methods (direct / oracle / single-round / iterative) = 48 outcomes.
- Development pilot only — not held-out evaluation and not industrial-domain validation.
- Aggregate accuracies (errors counted incorrect): direct 50%, oracle 66.7%, single 50%, iterative 50%.
- Retrieval-only smoke test recalled 7/8 annotated evidence documents.

Download SciFact data separately (not in Git): [`literature_agent/docs/SCIFACT_PILOT.md`](literature_agent/docs/SCIFACT_PILOT.md).

### Pump simulation

In MATLAB, from this repository root:

```matlab
cd('pump_simulator');
r = quickstart();
```

Validated on macOS with MATLAB R2026b. The quickstart runs healthy OP06 quasistatic coast-down and numerical checks in about 7.5 s on the acceptance machine; it needs no Python or Simulink. A full `operation="case"` additionally uses an existing NumPy/SciPy Python environment and took approximately 990 s for healthy OP05 and 1053 s for unbalance L1 OP05. Follow the [runtime README](pump_simulator/README.md) for exact requests and prerequisites. This is numerical/software acceptance, not real-pump or vibration-amplitude validation. The JSON entry point is available. The [pump MCP service](pump_mcp/README.md) exposes archived lookup/interpolation, and the [verification workflow](workflow/RUNBOOK.md) coordinates literature review and native MATLAB case execution. Automatic paper-to-physics parameter calibration and real-pump validation are not implemented; live end-to-end acceptance still requires the configured model and licensed MATLAB environment.

## Data and artifacts

| Artifact | In this repo? | Notes |
|---|---|---|
| Synthetic demo corpus / example claims | Yes | Software-test / demo data |
| SciFact pilot predictions & reports | Yes (packaged) | Raw SciFact corpus not included |
| SciFact `corpus.jsonl` / claims | No | Download from AllenAI release |
| FailureSensorIQ industrial gold set | No | Human-curated evaluation still required for industrial claims |
| Model API keys / `.venv` / local `runs/` | No | Keep private; gitignored |
| V8 pump runtime, tests, example summaries and frozen protocols | Yes, `pump_simulator/` | Accepted compact snapshot; raw datasets and large trajectories excluded |
| Historical pump result archives | No | Historical 2026-10-30 pilot is described above |
| Pump simulator requirements / meeting notes | Requirements retained in frozen V8-S1-v1.0; meeting notes external | Define scope and literature→simulator interface |

---

## Related resources

- Literature agent operator manual (English): [`literature_agent/README.md`](literature_agent/README.md)
- English workflow: [`literature_agent/workflow.md`](literature_agent/workflow.md)
- SciFact data-flow notes: [`literature_agent/dataflow-note.en.md`](literature_agent/dataflow-note.en.md)
- Software validation record: [`literature_agent/docs/VALIDATION.md`](literature_agent/docs/VALIDATION.md)
- FailureSensorIQ dataset / software: [IBM/FailureSensorIQ](https://github.com/IBM/FailureSensorIQ)
- Hugging Face dataset card: [ibm-research/FailureSensorIQ](https://huggingface.co/datasets/ibm-research/FailureSensorIQ)

The compact V8 package includes the frozen requirements and final acceptance reports. Shared planning notes, historical logs and large result archives remain outside this Git tree.

---

## License / citation

No project-level `LICENSE` or citation BibTeX is in the repo yet. For upstream work, follow FailureSensorIQ notices, SciFact, MATLAB / MathWorks references used by the pump requirements, and the licenses of any literature APIs we call.
