# FailureSensorIQ-Verification

Literature-Grounded and Physics-Based Verification of Industrial Failure-Sensor Relationships

This repository studies whether claimed relationships between industrial **assets**, **failure modes**, and **sensors** can be checked with two complementary methods:

1. **Literature-grounded verification** — retrieve scientific literature, extract traceable evidence, and judge a precise claim as `SUPPORTED`, `REFUTED`, or `INCONCLUSIVE`.
2. **Physics-based verification** — test conditional physical trends in reusable simulation models for selected asset classes.

The work sits next to the public [FailureSensorIQ](https://github.com/IBM/FailureSensorIQ) benchmark (NeurIPS 2025 Datasets & Benchmarks), which probes LLM knowledge of sensor–failure mappings derived from ISO documents. This repository is about **verification of those relationships**, not about regenerating the MCQA dataset.

> **Status (honest):** Working software and recorded pilots exist. They do **not** by themselves establish industrial-domain scientific accuracy, expert-reviewed gold labels, or end-to-end MATLAB/OpenModelica fault diagnosis. Demo corpora are synthetic. Real FailureSensorIQ industrial labels and commercial API keys are not shipped in Git.

---

## Motivation

Condition-based maintenance depends on knowing which sensors can indicate which failure modes under which operating conditions. LLM answers and dataset mappings can look plausible while still being:

- unsupported by published evidence,
- valid only under unstated conditions, or
- inconsistent with the physics of a given asset model.

This project aims to make those checks **auditable**: citations must resolve to source sentences; simulation claims must state governing physics, interventions, and limitations; conflicts and execution failures are preserved rather than silently converted into “no evidence.”

---

## Approach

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
- Simulation handoff records conditions and missing parameters; it does **not** launch a physics simulator.

Detailed English workflow: [`literature_agent/workflow.md`](literature_agent/workflow.md).  
Chinese package docs (primary CLI writeup): [`literature_agent/README.md`](literature_agent/README.md).

### Physics-based path (`simulation/`)

A five-asset **feasibility** package lives on branch [`simulation/five-model-feasibility`](https://github.com/jiatongliU7/FailureSensorIQ-Verification/tree/simulation/five-model-feasibility/simulation) and is **not yet merged into `main`**.

| Asset class | Tooling | Intervention tested (summary) |
|---|---|---|
| Lithium-ion battery | PyBaMM SPMe + SEI | Initial SEI thickness vs discharge voltage |
| Induction motor | motulator | Stator resistance ↑ vs mean torque |
| PMSM | motulator | Uniform flux loss vs torque at fixed \(i_q\) |
| Gas turbine / turbojet | pyCycle design model | Compressor efficiency sensitivity |
| Robot actuator | MuJoCo minimal plant | Joint viscous damping |

Each class has one baseline and two degradation settings (15 cases). Recorded runs report internal model-consistency verdicts under stated conditions. They are **not** measurement-validated fault diagnostics, and they do not execute MATLAB or OpenModelica. Upstream libraries and exclusions are documented in that branch’s `simulation/README.md` and `simulation/provenance/`.

Literature reports emit a `simulation_handoff` object intended for later coupling; automatic closed-loop literature→simulation execution is not implemented on `main`.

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

On branch `simulation/five-model-feasibility`, an additional top-level `simulation/` tree holds scripts, locked dependencies, results, plots, and reports.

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

### Physics simulation (other branch)

```bash
git fetch origin simulation/five-model-feasibility
git checkout origin/simulation/five-model-feasibility -- simulation
cd simulation
python3 -m venv .venv
.venv/bin/pip install -r requirements-lock.txt
.venv/bin/python scripts/run_models.py
.venv/bin/python scripts/verify_results.py
.venv/bin/python scripts/build_reports.py
```

Or browse the tree on GitHub without merging: [simulation/ on that branch](https://github.com/jiatongliU7/FailureSensorIQ-Verification/tree/simulation/five-model-feasibility/simulation).

---

## Data and artifacts expectations

| Artifact | In this repo? | Notes |
|---|---|---|
| Synthetic demo corpus / example claims | Yes | Marked demo / software-test data |
| SciFact pilot predictions & reports | Yes (packaged) | No raw SciFact corpus |
| SciFact `corpus.jsonl` / claims | No | Download from AllenAI release |
| FailureSensorIQ industrial gold set | No | Not shipped; literature README notes human-curated evaluation is still required |
| Model API keys / `.venv` / local `runs/` | No | Keep private; gitignored |
| Simulation CSVs, plots, reports | On `simulation/five-model-feasibility` | Feasibility artifacts with SHA manifests |

---

## Related resources

- Literature agent operator manual (Chinese): [`literature_agent/README.md`](literature_agent/README.md)
- English workflow & presentation notes: [`literature_agent/workflow.md`](literature_agent/workflow.md)
- Data-flow examples from SciFact runs: [`literature_agent/dataflow-note.en.md`](literature_agent/dataflow-note.en.md) ([中文](literature_agent/dataflow-note.zh.md))
- Software validation record: [`literature_agent/docs/VALIDATION.md`](literature_agent/docs/VALIDATION.md)
- FailureSensorIQ dataset / software: [IBM/FailureSensorIQ](https://github.com/IBM/FailureSensorIQ)
- Hugging Face dataset card: [ibm-research/FailureSensorIQ](https://huggingface.co/datasets/ibm-research/FailureSensorIQ)

Some project planning notes and shared registers live in Google Drive / Docs outside this repository. Those materials are not mirrored here.

---

## License / citation

No project-level `LICENSE` or formal citation BibTeX is present in this repository yet. When citing upstream work, use the FailureSensorIQ paper/software notices and the licenses of PyBaMM, motulator, pyCycle, MuJoCo, SciFact, and any literature APIs you call.
