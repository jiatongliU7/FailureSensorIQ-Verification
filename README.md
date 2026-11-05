# FailureSensorIQ-Verification

Literature-Grounded and Physics-Based Verification of Industrial Failure-Sensor Relationships

This repository studies whether claimed relationships between industrial **assets**, **failure modes**, and **sensors** can be checked with complementary methods:

1. **Literature-grounded verification** — retrieve scientific literature, extract traceable evidence, and (when asked) judge a precise claim as `SUPPORTED`, `REFUTED`, or `INCONCLUSIVE`.
2. **Physics-based verification** — run asset simulators (currently focused on **centrifugal pumps**, with transformers discussed as a parallel track) to see whether a fault produces an observable sensor response under stated operating conditions.

The intended coupling is that the literature agent supplies **usable knowledge for simulation** (parameters, ranges, units, conditions, mechanism evidence, source passages, and gaps), while the **simulator** produces conditioned physical outcomes that can support or leave open a failure–sensor relation. Early project discussion also treats the literature agent and simulator as **two modules**, with the simulator (not the LLM alone) as the preferred source of the final relation check when literature-only verdicts are unreliable.

The work sits next to the public [FailureSensorIQ](https://github.com/IBM/FailureSensorIQ) benchmark (NeurIPS 2025 Datasets & Benchmarks), which probes LLM knowledge of sensor–failure mappings derived from ISO documents. This repository is about **verification of those relationships**, not about regenerating the MCQA dataset.

> **Status (honest):** A runnable literature agent and recorded SciFact / pump-related pilots exist. They do **not** establish measured-device validation of the pump model, a complete FailureSensorIQ industrial gold evaluation, or an automated closed loop from literature retrieval into MATLAB. Demo corpora are synthetic. Commercial API keys are not shipped in Git. Pump MATLAB coefficients used in the recorded re-run are **illustrative**.

---

## Motivation

Condition-based maintenance depends on knowing which sensors can indicate which failure modes under which operating conditions. LLM answers and dataset mappings can look plausible while still being:

- unsupported by published evidence,
- valid only under unstated conditions, or
- inconsistent with the physics of a given asset model.

Project meetings noted that asking the literature agent alone for a final relation verdict often yields **`INCONCLUSIVE`** on industrial pump relations, so a stronger path is: literature → structured simulation inputs → physics experiment → conditioned support / inconclusive / (narrow) counter-evidence. Auditable checks matter on both sides: citations must resolve to source sentences; simulation claims must state governing physics, interventions, operating conditions, and limitations.

---

## Approach

### How the modules are meant to connect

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

From the pump simulator requirements and meeting discussion:

- **Literature agent role (for simulation):** provide parameter values or ranges, units, applicable conditions, mechanism justification, source passages, and unresolved gaps. Keep missing values missing; mark assumptions and run sensitivity analysis when assumptions are used. Do not invent a new coupling topology per relation.
- **Simulator role:** take pump configuration, operating conditions, fault parameters, and model settings; run matched healthy/fault experiments; return sensor-level quantities (or intermediates with an explicit conversion).
- **Evidence caution:** using literature to configure a model and then simulating is a **hybrid** workflow. Literature excerpts and that simulation run are not two fully independent proofs of the same relation.
- **Not automated on `main`:** the literature package already emits a `simulation_handoff` object (asset/fault/sensor, evidence conditions, required manual inputs, `ready_to_simulate: false`). It does **not** launch MATLAB or fill pump coefficients from papers automatically.

A third **verification / feedback** idea (e.g. VLM inspection of plotted time series feeding back into the simulator) was discussed in project meetings as a desirable architecture for the class project; it is **not** implemented in this repository.

### Literature-grounded path (`literature_agent/`)

Implemented and documented on `main` (Python package **v0.3.0**).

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

Key design choices:

- Verdicts are `SUPPORTED` / `REFUTED` / `INCONCLUSIVE`. Missing evidence is not treated as refutation.
- Citation checks prove a quotation exists in supplied text; they do **not** independently prove the model’s scientific interpretation.
- Default per-claim budgets: up to **3** search rounds, **8** queries, **10** model-call attempts.
- Runs persist SQLite event traces; REST and MCP interfaces can read them.
- Simulation handoff records conditions and missing parameters needed for a later physics run; it does **not** execute a physical simulation.

Detailed English workflow: [`literature_agent/workflow.md`](literature_agent/workflow.md).  
Chinese package docs (primary CLI writeup): [`literature_agent/README.md`](literature_agent/README.md).

### Physics-based path (pump simulator focus)

Authoritative materials for the physics track (outside the shipped Git tree, but defining project scope) specify a **unified centrifugal-pump simulator** aligned with FailureSensorIQ pump mappings:

| Scope item | Stated target |
|---|---|
| Fault classes | 8: impeller damage, seal damage, impeller eccentricity, bearing damage, bearing wear, installation fault, unbalance, misalignment |
| Sensor / output classes | 10: speed, pressure/vacuum, power, temperature, vibration, fluid leakage, oil leakage, coast-down time, length measurement, oil debris |
| Positive relations (deduped mapping) | 36 pump relations from FailureSensorIQ accompanying data (mapping counts ≠ independently verified relations) |
| Modeling style | Component-level simplified physics (not whole-pump 3D CFD/FEA as the starting point); enough fidelity to answer selected relations with stated validation limits |
| Suggested modules | Hydraulics & drive; rotor/bearing dynamics; thermal; seal/leakage; wear & debris — coordinated through one entry point |

Each target output should be **direct**, **derivable via an explicit formula/table/small model**, or honestly left at a **mechanism-proxy** layer (not enough to claim sensor-relation support). Healthy vs fault comparisons must share pump configuration and external conditions, changing only the fault parameters of interest. Suggested first-round factorial design in the requirements (healthy / light / medium / severe × speed × network load) is a **project starting point**, not a universal standard.

**Recorded MATLAB pump re-run (2026-10-30):** MATLAB R2026b (`26.2.0.3386108`), macOS ARM, base `ode45`, **1800 s** per case. The console log states explicitly: *“Model coefficients are illustrative; no measured-device validation. Inputs include prescribed fault parameters, not agent observations.”* Numerical checks passed; that is **not** real-device validation.

Baseline set (5 cases): `healthy`, `impeller_loss`, `bearing_friction`, `combined_fault`, `healthy_speed_reduction`.  
NPSH / cavitation set (7 cases), including healthy and impeller-loss references, low-pressure without cavitation loss, mild/severe NPSH deficit, and interventions (speed reduction or pressure recovery). Example observed trends under those **illustrative** settings include impeller loss cutting final flow by about **16%**, a healthy **10%** speed-command reduction cutting flow by about **13%**, and severe NPSH deficit producing cavitation head loss on the order of **19%** (see the console log for full tables). Operating-condition dependence is intentional: the same relation can look different when speed or suction pressure changes.

Transformer thermal / electrical cases were discussed in project meetings as a second focus after screening many candidate models; detailed transformer simulator code and validated numbers are **not** part of this Git checkout. Meeting figures (e.g. top-oil temperature rises under injected fault vs hotter weather/higher load) were presented as **model-setting results still needing real-data checks**.

Pump simulator **source code, locked MATLAB projects, and result archives are not currently published in this repository’s `main` tree.** Reproduction requires the team’s MATLAB pump project and the requirements document used to define outputs and acceptance checks.

---

## Repository layout

```text
FailureSensorIQ-Verification/
├── README.md                 ← this file
└── literature_agent/         ← literature verification prototype (on main)
    ├── literature_agent/     ← Python package
    ├── examples/             ← configs, demo corpus, sample claims
    ├── docs/                 ← OpenAPI, validation notes, reporting diagrams
    ├── experiments/          ← packaged SciFact development pilot (2026-10-29)
    ├── tests/
    ├── workflow.md           ← English workflow (slide-ready)
    ├── dataflow-note.en.md   ← English data-flow walkthrough (SciFact examples)
    ├── dataflow-note.zh.md   ← Chinese counterpart
    └── README.md             ← full operator manual (Chinese)
```

Physics requirements, MATLAB console logs, and meeting transcripts used to write this overview live with the project team (and may be mirrored in internal project storage); they are not duplicated under `literature_agent/`.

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

Results are written under the config’s `data_dir` (SQLite store, JSON, Markdown). Relative paths in configs resolve relative to the **config file’s directory**.

### Useful commands

| Command | Purpose |
|---|---|
| `verify` | Verify one claim |
| `search` | Search configured literature sources |
| `batch` / `evaluate` | JSONL batch verification / gold evaluation |
| `ingest` | Import a local PDF/text into a new corpus JSONL |
| `serve` | Local REST API (default `127.0.0.1:8765`) |
| `mcp` | stdio MCP tools |
| `trace` / `doctor` | Read a run’s events / check local config |

Environment variables (export in the shell; `.env` is **not** auto-loaded): see [`literature_agent/.env.example`](literature_agent/.env.example). Typical keys: `LIT_MODEL_API_KEY`, `LIT_API_TOKEN`, `OPENALEX_API_KEY`, `SEMANTIC_SCHOLAR_API_KEY`.

Model backends: `none` (dry-run / retrieval-only), local **Ollama**, or any **OpenAI-compatible** Chat Completions endpoint. Example configs live in `literature_agent/examples/`.

Full REST contract: [`literature_agent/docs/openapi.json`](literature_agent/docs/openapi.json).

### Reproduce the SciFact development pilot

Packaged snapshot: [`literature_agent/experiments/scifact_pilot_2026-10-29/`](literature_agent/experiments/scifact_pilot_2026-10-29/).

- 12 SciFact **train** claims × 4 methods (direct / oracle / single-round / iterative) = 48 outcomes.
- Development pilot only — not held-out evaluation and not industrial-domain validation.
- Aggregate accuracies in that package (errors counted incorrect): direct 50%, oracle 66.7%, single 50%, iterative 50%.
- Retrieval-only smoke test recalled 7/8 annotated evidence documents.

Download SciFact data separately (not in Git): see [`literature_agent/docs/SCIFACT_PILOT.md`](literature_agent/docs/SCIFACT_PILOT.md).

### Physics / pump simulation

There is **no** pump MATLAB tree on `main` to `pip install` yet. To work from the documented requirements and recorded console re-run:

1. Use the pump simulator requirements (8 faults × 10 sensor outputs, module split, acceptance checklist).
2. Re-run the team MATLAB centrifugal-pump project under MATLAB R2026b (or the version recorded in the console log).
3. Treat numerical “validation passed” in that log as **solver / archive checks**, not measured-device validation.
4. When bridging from the literature agent, map retrieved evidence into the simulator’s top-level config (structure, operating point, fault parameters, per-module parameters) without silently filling missing coefficients.

---

## Data and artifacts expectations

| Artifact | In this repo? | Notes |
|---|---|---|
| Synthetic demo corpus / example claims | Yes | Marked demo / software-test data |
| SciFact pilot predictions & reports | Yes (packaged) | No raw SciFact corpus |
| SciFact `corpus.jsonl` / claims | No | Download from AllenAI release |
| FailureSensorIQ industrial gold set | No | Not shipped; literature README notes human-curated evaluation is still required |
| Model API keys / `.venv` / local `runs/` | No | Keep private; gitignored |
| Pump MATLAB project + result archives | No (not on `main`) | Recorded 2026-10-30 console re-run: 5 baseline + 7 NPSH cases; illustrative coefficients |
| Pump simulator requirements / meeting notes | External / project store | Define scope and literature→simulator interface expectations |

---

## Related resources

- Literature agent operator manual (Chinese): [`literature_agent/README.md`](literature_agent/README.md)
- English workflow & presentation notes: [`literature_agent/workflow.md`](literature_agent/workflow.md)
- Data-flow examples from SciFact runs: [`literature_agent/dataflow-note.en.md`](literature_agent/dataflow-note.en.md) ([中文](literature_agent/dataflow-note.zh.md))
- Software validation record: [`literature_agent/docs/VALIDATION.md`](literature_agent/docs/VALIDATION.md)
- FailureSensorIQ dataset / software: [IBM/FailureSensorIQ](https://github.com/IBM/FailureSensorIQ)
- Hugging Face dataset card: [ibm-research/FailureSensorIQ](https://huggingface.co/datasets/ibm-research/FailureSensorIQ)

Some project planning notes, pump requirements PDFs, MATLAB logs, and shared registers live outside this Git tree. Those materials are not mirrored here by default.

---

## License / citation

No project-level `LICENSE` or formal citation BibTeX is present in this repository yet. When citing upstream work, use the FailureSensorIQ paper/software notices, SciFact, MATLAB / MathWorks references cited by the pump requirements, and the licenses of any literature APIs you call.
