# FailureSensorIQ Literature Agent

The Literature Agent checks a specific claim about an asset, a failure mode and a sensor. It returns a verdict, traceable evidence, runtime metrics and a handoff for simulation. It supports interchangeable model and search providers, REST, MCP and the legacy CLI.

**Research prototype.** The bundled demo corpus is synthetic. This package includes a converter for positive FailureSensorIQ mappings. Supply the upstream data, model credentials and papers separately. Industrial evaluation still requires human-reviewed labels. The agent package includes neither a 50-relation gold set nor a MATLAB model.

[HPML benchmarks and reproduction instructions](benchmarks/README.md) cover local indexing, caching, concurrent request deduplication and SQLite writes. Reuse one agent across requests to amortize setup costs.

## From a relation to a simulator request

Use `prepare` with `asset / fault / sensor` to collect parameters, validate citations and search for missing evidence. A deterministic adapter builds a **case 3.0** request for the simulator on `main`. Preparation stops before MATLAB execution and leaves the relation verdict open. Use `verify` for the literature-only baseline.

```text
Asset, fault and sensor
  → Build the evidence checklist with all physical values initially null
  → Search within budget, extract source sentences, check citations, values, units and conflicts
  → Search again for missing evidence
  → Map explicit execution choices to case 3.0 JSON
  → Return simulator_input, evidence, missing execution choices and missing evidence
```

**The two checklists serve different purposes.**

- `requirements.required_inputs` describes the native fields `schema_version / operation / run_id / fault_type / severity / variant / op / ambient_C`. The native interface allows omission of `scenario_id`. The adapter requires it to prevent silently selecting NOM.
- `requirements.evidence_plan` is the dynamic literature checklist. Its `required_inputs / parameters / missing / retrieval_targets` guide retrieval and follow-up searches. The target sensor determines which evidence to collect and which output to read. The simulator runs the registered coupled model with all its modules.

The simulator loads its pump configuration from a registered scenario and healthy seed. It rejects arbitrary physical overrides. Densities, curves and clearances from papers remain evidence. The adapter never rounds these values to the nearest severity, operating point (OP) or PB scenario. It derives `fault_type` from the relation and takes the version, operation and any uniquely determined variant from the protocol. Use `simulation_config` to specify the operating point, severity, ambient temperature and scenario. Select a variant explicitly for seals and misalignment. Without execution settings, retrieval still works and the report lists missing choices.

### Inspect requirements, prepare evidence and export offline

Inspect the native interface and literature checklist without searching, calling a model or creating a database.

```bash
python3 -m literature_agent requirements \
  --asset pump --fault 'bearing wear' --sensor temperature
```

Run a local dry run with synthetic sources and manually selected demo settings.

```bash
python3 -m literature_agent --config examples/config.local.json prepare \
  --asset pump --fault 'bearing wear' --sensor temperature \
  --simulation-config examples/simulation.case-selection.json --dry-run > preparation.json
```

The example uses `severity=3 / variant=primary / op=5 / ambient_C=25 / scenario_id=NOM`. These choices have no implied literature support. You may omit `--simulation-config`. Missing coordinates stay unset. For real evidence, configure literature sources and a model, then remove `--dry-run`. Model calls may incur charges. Load credentials explicitly because the program does not read `.env` automatically.

Export a saved preparation report or requirements JSON as a native MATLAB request. This step needs no retrieval, model or database.

```bash
python3 -m literature_agent export-simulation preparation.json \
  --simulation-config examples/simulation.case-selection.json --output simulator-input.json
```

Omit the second argument if the report already contains every choice. Export writes only the native request, stripping the surrounding report and evidence. It rejects missing choices, invalid values, conflicting faults and existing output paths. The exporter generates a fresh safe `run_id`. If you supply your own, ensure it is unused.

```json
{
  "schema_version": "3.0",
  "operation": "case",
  "run_id": "lit_example_unique_id",
  "fault_type": "bearing_wear",
  "variant": "primary",
  "severity": 3,
  "op": 5,
  "ambient_C": 25,
  "scenario_id": "NOM"
}
```

In MATLAB, run the existing entry point from the simulator directory.

```matlab
addpath('src');
r = v8_run('/absolute/path/simulator-input.json');
```

### Report fields and readiness

Preparation reports use `simulation-preparation-v2`. Checklists use `simulation-requirements-v2`.

| Field | Meaning |
|---|---|
| `simulation_handoff.simulator_input` | Complete native request validated against the case schema, otherwise null |
| `request_template / missing` | Draft request and outstanding execution choices. Never submit an incomplete template. |
| `request_valid / inputs_complete` | The request passes interface checks. Solver success and physical applicability remain untested. |
| `parameters / evidence / missing_evidence` | Literature values, source locations and gaps for follow-up. These stay outside the simulator request. |
| `evidence_complete / evidence_ready` | Whether all evidence fields are populated and whether evidence checks pass, respectively |
| `ready_to_simulate` | Requires a valid request and passing evidence checks. Drafts, synthetic sources, conflicts and execution errors block automatic approval. |
| `observation` | Output paths under `outputs.*` and `relation_features.PAxxx.feature`, with units. Used only to read results. |
| `contract / selection_provenance` | Interface version, source commit and file hashes, plus each field's origin in the protocol, relation or explicit selection |

A dry run can return `request_valid=true` alongside `ready_to_simulate=false`. This checks the format without claiming complete evidence or a finished simulation. Parameters from different papers or scenarios remain pending reconciliation. Changing flags cannot reconcile them.

The source sentence must support the exact value and unit. For example, `5 mm` cannot justify `5 m`. Strings must occur in the source. Review two-column tables and applicability manually. Zero is valid. Booleans, NaN and fabricated quotations cannot satisfy requirements. Ranges stay intact without automatic midpoint selection.

### Interfaces and maintenance

```python
from literature_agent.simulator import export_simulator_input
relation = {"asset": "pump", "fault": "bearing wear", "sensor": "temperature"}
selection = {"severity": 3, "variant": "primary", "op": 5, "ambient_C": 25, "scenario_id": "NOM"}
plan = agent.requirements(relation, simulation_config=selection)
report = agent.prepare_simulation(relation, dry_run=True, simulation_config=selection)
request = export_simulator_input(report)
```

- REST endpoints `POST /v1/requirements` and `POST /v1/prepare` accept `relation` and optional `simulation_config`. Preparation also accepts `dry_run`. The `POST /v1/export-simulation` endpoint accepts `report` and optional `simulation_config`, returning `simulator_input`.
- MCP tools `get_simulation_requirements` and `prepare_simulation` accept optional `simulation_config`. Use `export_simulation_input` for offline export.
- Extra parameters, gold labels and evaluation fields in the input relation stay out of search and extraction prompts. Only the adapter consumes execution settings.
- `literature_agent/rules/simulator_input.schema.json` is a byte-for-byte copy of the native schema. The `simulator_contract.json` snapshot pins fault and observation mappings, 45 scenarios, nine OPs, severity definitions and source hashes. Tests detect drift from the repository simulator. Review both snapshots after simulator changes.
- `rules/pump.json` retains the draft retrieval targets marked `literature_evidence_only`. Setting `requirements_path` replaces only the server's literature checklist. Native validation and restrictions on physical overrides still apply.
- This adapter targets the live MATLAB case interface. Archived MCP lookups and interpolation cannot substitute for a fresh run. Check `path_implemented / in_valid_range / formal_relation_feature_ready` at runtime for oil leakage, debris, TIME and variant-specific coverage. A valid request may still lack observations.

## Standalone runtime improvements (v0.3)

### Bounded parallelism and strong scaling

`batch()` and `prepare_batch()` schedule independent relations concurrently and return results in input order.
Each relation retains its own retrieval, extraction, follow-up searches, citation checks, budget and stopping rules.
The default is `batch_workers=1`. Enable parallelism in the server configuration or CLI.

```json
{"batch_workers": 4, "max_search_concurrency": 8, "max_model_concurrency": 8}
```

- `batch_workers` sets the number of workers per batch (1–16).
- `max_search_concurrency` limits simultaneous provider and PDF calls per agent (1–64, default 8).
- `max_model_concurrency` limits simultaneous model calls per agent (1–64, default 8). Waiting for a shared result takes no slot.
- `workers` still controls per-search parallelism and REST admission. Batches on the same agent share the global call limits.
  Each agent or process has its own concurrency limits. Per-minute quotas are separate.

These local examples incur no model charges.

```bash
python3 -m literature_agent --config examples/config.batch.local.json prepare-batch \
  examples/pump_relations.jsonl --dry-run \
  --simulation-config examples/simulation.case-selection.json
python3 -m literature_agent --config examples/config.local.json batch \
  examples/claims.jsonl --batch-workers 4 --dry-run
```

In Python, call `agent.prepare_batch(relations, dry_run=True, simulation_config=selection)`.
A batch shares execution settings. Multiple requests cannot share a single explicit `run_id`. Each report lists any missing choices.
The REST endpoint `POST /v1/prepare-batch` accepts `relations / dry_run / simulation_config` and returns `reports`.
MCP provides `prepare_simulation_batch` and `verify_claims`. Clients cannot override server worker counts or call limits.

The agent validates the entire input list and execution settings before starting and persists each result. On unexpected exceptions, it stops assigning new work,
waits for active tasks to finish and raises the exception. Custom models and providers must support concurrent calls when parallelism is enabled.

The [strong scaling experiment](benchmarks/STRONG_SCALING.md) follows Lecture 7. It holds 80 relations fixed and measures elapsed time,
throughput, p95 latency, speedup and efficiency with 1, 2, 4 and 8 workers.
Local dry runs and offline workloads with controlled delays are reported separately. These timings exclude online LLM inference and physical simulation.

The agent runs independently of DeepSeek Harness. **No Harness, Cordis, Node.js or DeepSeek account is required.** This project implements its own runtime, planning policy and event log. Tool separation, explicit execution loops and persistent events inspired the design. No upstream code was copied.

### Runtime behavior

1. **Bounded retrieval.** After the initial pass, missing evidence, unspecified conditions or conflicts trigger follow-up queries. A conclusive result stops the search.
2. **Deterministic planning.** English rules choose follow-up keywords from validated evidence gaps. Planning requires no extra model call and ignores instructions in source text. Vocabulary coverage depends on the rules.
3. **Shared budget.** Each claim defaults to `max_search_rounds=3`, `max_total_queries=8` and `max_model_calls=10` attempts. Cache hits consume call budget without duplicate token charges. Each query may contact multiple sources.
4. **Evidence retention.** Reranking preserves earlier counterexamples. Contradictory evidence across rounds forces abstention.
5. **Registered tools.** Retrieval, follow-up planning, full-text fetching and model judgment use an internal `ToolRegistry`. Neither models nor papers can register or run arbitrary shell tools.
6. **Persistent traces.** SQLite stores ordered events and per-round checkpoints, including tool status, budget consumption and stop reasons. Checkpoints aid diagnosis. **Interrupted runs do not resume automatically.** After a crash, a final `running` status means completion was never recorded.

The existing model protocol, REST and MCP tools and legacy CLI remain available. Inspect traces with the following commands.

```bash
.venv/bin/python -m literature_agent --config examples/config.local.json trace RUN_ID
curl http://127.0.0.1:8765/v1/runs/RUN_ID
```

REST authentication is unchanged. MCP provides `get_run_trace(run_id)`. Report schema 3 adds `rounds`, `round_syntheses`, `stop_reason` and `trace_id`. Each round's synthesis appears in `round_syntheses`. The top-level `synthesis` holds the final one.

| Stop reason | Meaning |
|---|---|
| `conclusive_evidence` | Conclusive evidence with no conflict across rounds |
| `dry_run` | Retrieval only, without inference or follow-up rounds |
| `no_new_documents` / `no_new_queries` | No new material or actionable queries |
| `round_limit` / `query_budget` / `model_budget` | Round, query or model budget reached |
| `execution_error` / `search_error` | Verification or search failed and the agent abstained |

Set `max_search_rounds: 1` for the single-round baseline in `examples/config.baseline.json`. Hold the model, gold test set and budget fixed for comparisons. Measuring any accuracy gain from multiple rounds requires an experiment beyond software tests.

## 1. Quick start

Use Python **3.11+**. From the repository root, enter `literature_agent/`, create a virtual environment and install the package.

```bash
cd literature_agent
python3.11 -m venv .venv
.venv/bin/python -m pip install -e '.[all]'
```

Start with a retrieval demo that consumes no model credits.

```bash
.venv/bin/python -m literature_agent --config examples/config.local.json verify \
  'A broken rotor bar is associated with stator current spectral sidebands at fixed load.' \
  --asset 'induction motor' --fault 'broken rotor bar' \
  --sensor 'stator current' --conditions 'fixed load' --dry-run
```

The configured `data_dir` holds SQLite data and per-run JSON and Markdown reports. A dry run always returns `INCONCLUSIVE` and skips model verification. Relative paths resolve against **the directory containing the configuration file**.

```bash
.venv/bin/python -m literature_agent --config examples/config.local.json doctor
.venv/bin/python -m unittest discover -s tests -v
```

`doctor` checks that the configuration and local corpus load successfully. It skips remote connectivity tests.

## 2. Verification workflow

```text
Specific claim + asset, fault, sensor and operating conditions
  → Generate neutral search terms deterministically
  → Search local files, arXiv, OpenAlex and Semantic Scholar
  → Deduplicate by DOI, title and text while preserving source aliases
  → Rank with BM25 and optionally fetch public PDFs
  → Split at sentence boundaries, preserving PDF pages and sentence IDs
  → Extract evidence from each chunk with the model
  → Validate document and sentence IDs and reconstruct quotations from the source
  → Ask the model to synthesize a verdict using only the quotations
  → Check conflicts and errors, then produce a report, evidence cards and simulation handoff
```

- Possible verdicts are `SUPPORTED`, `REFUTED` and `INCONCLUSIVE`.
- Missing evidence warrants abstention. The prompt also asks the model to abstain when conditions differ or when a causal claim has only correlational support.
- Citation checks establish that a quotation appears in the input. Scientific interpretation still requires review.
- The agent deduplicates papers across platforms. Different papers can describe the same experiment. Local `study_group` annotations appear in reports pending verification.
- Search, model or citation failures yield `partial_error` and prevent a conclusive verdict. If full-text retrieval fails, the agent can use the abstract and records the limitation.
- If chunks support opposing conclusions, the agent retains both sides and forces `INCONCLUSIVE` so reviewers can check the conditions.
- Reports distinguish abstracts, extracted PDF text and metadata-only records. Metadata cannot serve as evidence. PDFs without a text layer raise an explicit error. OCR is unavailable.
- The handoff lists conditions mentioned in evidence and missing parameters. **The agent leaves unknown severity, sampling rates and physical parameters unset and does not run simulations.**

## 3. Interchangeable model backends

### Ollama

In `examples/config.ollama.json`, set `model` to a model installed locally.

```bash
.venv/bin/python -m literature_agent --config examples/config.ollama.json verify \
  'A broken rotor bar is associated with stator current spectral sidebands at fixed load.'
```

The adapter uses non-streaming `/api/chat` requests with JSON Schema. The model must follow structured output instructions.

### Chat Completions-compatible services

Edit `examples/config.online.json` as shown below.

```json
{
  "data_dir": "../runs/online",
  "sources": ["arxiv", "openalex", "semantic_scholar"],
  "model_backend": "openai_compatible",
  "model": "YOUR_MODEL_ID",
  "model_base_url": "https://YOUR_ENDPOINT/v1",
  "model_key_env": "LIT_MODEL_API_KEY",
  "response_format": "json_schema"
}
```

Read keys from environment variables. **Keep keys out of configuration files and Git.** The file `.env.example` documents the variables. Load `.env` explicitly.

```bash
export LIT_MODEL_API_KEY='your-key'
.venv/bin/python -m literature_agent --config examples/config.online.json verify \
  'Bearing damage increases measured vibration under the stated operating conditions.' \
  --asset 'induction motor' --fault 'bearing damage' --sensor 'accelerometer'
```

Set `model_base_url` through `/v1`. The adapter appends `/chat/completions`. For services without strict JSON Schema support, explicitly select `response_format: "json_object"` or `"none"`. Local validation still runs and the adapter never switches protocols silently. Extra options depend on the backend. Ollama uses `num_predict` and `num_ctx`. Chat Completions uses options such as `max_completion_tokens`.

Override settings with `LIT_MODEL`, `LIT_MODEL_BACKEND` and `LIT_MODEL_BASE_URL`. Without rates, `cost_usd` is `null`. Set `input_usd_per_million` and `output_usd_per_million` to estimate cost from reported tokens. Cache hits incur no duplicate charge. The original usage appears in `original_usage`. When failed calls leave billing unknown, aggregate usage is `null`.

### Small OpenAI baseline

`examples/config.openai.luna.json` uses `gpt-6-luna`, `reasoning_effort=low` and strict JSON output. Each claim gets one round, up to two queries, three papers, one chunk per paper and four model calls. Model caching is disabled for timing. Sources are arXiv and OpenAlex. The October 30, 2026 connectivity test returned HTTP 429 from Semantic Scholar, so this configuration excludes it.

Create a Git-ignored `.env` in this directory, set `LIT_MODEL_API_KEY` and load it explicitly before running.

```bash
set -a
source .env
set +a
python3 -m literature_agent --config examples/config.openai.luna.json \
  batch data/failuresensoriq_sample.jsonl
```

The test machine's macOS Python 3.13 installation lacked a default CA path. The test used the system CA with HTTPS verification enabled. For the same local error, run `export SSL_CERT_FILE=/etc/ssl/cert.pem` before starting.

The strict API schema used in this test excluded `uniqueItems`. Local `validate_decision` still rejects duplicate sentence IDs. The same citation checks and failure handling apply across model backends.

`examples/config.openai.sol.json` switches to `gpt-6.1-sol` while preserving Luna's queries, reasoning effort, chunks and call budget. Reports go to a separate directory. Use identical inputs for comparison. Report agreement and conclusive coverage separately from accuracy against human labels.

`examples/config.openai.sol.multiround.json` enables follow-up searches with up to three rounds, six total queries and 12 model calls per claim. Each round allows two queries, three papers and one chunk per paper. Conclusive results stop early. Load the environment variables before running.

```bash
python3 -m literature_agent --config examples/config.openai.sol.multiround.json \
  batch data/failuresensoriq_sample.jsonl
```

The larger search and model budgets make this an unequal-cost comparison. The workspace record `context/AGENT_PERFORMANCE_SOL_MULTIROUND.md` covers the same ten cases on October 30, 2026. The last two exhausted the shared IP's daily OpenAlex quota. Set `OPENALEX_API_KEY` to use your own quota or wait for a reset. Any source error yields `partial_error`. Count it separately from successful `INCONCLUSIVE` results.

### Custom models

The Python protocol lives in `literature_agent/models.py`.

```python
from literature_agent.models import Completion
from literature_agent.agent import LiteratureAgent
from literature_agent.config import Settings

class MyModel:
    model = "my-model"
    identity = "my-model-version-and-settings-v1"  # Change when the model or settings change.

    def generate(self, messages: list[dict], schema: dict) -> Completion:
        # Call your model service and return a JSON string.
        # The text must match the supplied schema. Do not return a Python dict.
        text, input_tokens, output_tokens = your_model_call(messages, schema)
        return Completion(text, {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost_usd": None,
        })

agent = LiteratureAgent(Settings.load("examples/config.local.json"), model=MyModel())
result = agent.verify({"claim": "Your precise claim", "conditions": "Your conditions"})
```

Implement `your_model_call` for your service. The legacy `core.verify(..., client=...)` and `.complete(messages) -> (text, usage)` interfaces remain available.

## 4. Literature sources and real documents

Set `sources` to any combination of `local`, `arxiv`, `openalex` and `semantic_scholar`. Optional credentials are `OPENALEX_API_KEY` and `SEMANTIC_SCHOLAR_API_KEY`. Rate limits, authentication issues and network failures appear in `search_trace` separately from empty results. Each process spaces arXiv requests at least three seconds apart.

```bash
.venv/bin/python -m literature_agent --config examples/config.local.json search 'motor rotor stator current'
```

With `fetch_fulltext: true`, the agent tries public HTTPS PDF links supplied by providers. It validates DNS addresses, pins the connection and limits file size and page count. It respects paywalls and skips paid full-text services. The abstract remains available if the download fails.

Import a local PDF with the `[pdf]` or `[all]` extra installed.

```bash
.venv/bin/python -m literature_agent ingest /absolute/path/paper.pdf \
  --title 'Actual paper title' --url 'https://doi.org/actual-doi' \
  --output /absolute/path/paper.jsonl
```

Choose a new output file, then add its JSONL path to `corpus_paths`. UTF-8 text is also supported. PDF pages start at 1 and sentence IDs at 0. Check quotations manually because two-column layouts can disrupt extraction order.

Each JSONL line represents one document.

```json
{"id":"paper-001","title":"Actual title","url":"https://...","doi":"10.x/...","text_source":"abstract","sentences":["Exact sentence one.","Exact sentence two."],"synthetic_demo":false,"study_group":"optional-manually-curated-study-id"}
```

SciFact records with `id`, `title` and an `abstract` array of sentences are also accepted. Format compatibility alone says nothing about industrial applicability. Retrieval uses BM25. There is no built-in embedding model, multilingual translation, neural reranker or OCR.

Implement `SearchProvider.search(query, limit) -> list[dict]` and inject custom providers through `LiteratureAgent(..., providers=[...])`. See `documents.document` for the record format. Configuration source names are limited to built-in adapters.

## 5. Batch processing and evaluation

### Convert FailureSensorIQ templates

Run from this directory with the upstream `FailureSensorIQ/` checkout alongside the team repository.

```bash
python3 -m literature_agent.convert_claims \
  ../../FailureSensorIQ/mcqa_preparation/data/multi_answer.json \
  --output data/failuresensoriq_claims.jsonl
```

The converter selects `mc_targets=1` options from `relevant_sensors_for_failure_mode` and `relevant_failure_modes_for_sensor`. It expands them and deduplicates by `(asset, fault, sensor)` in first-seen order. The recorded upstream file yielded 470 distinct claims from 229 records. Positive `single_answer.json` inputs also work. Negative `irrelevant_*` questions raise an error to prevent inverted claims.

Each JSONL line uses the template `For the asset type "{asset}", measurements of "{sensor}" can provide diagnostic information about "{fault}".`

```json
{"claim":"For the asset type \"electric motor\", measurements of \"current\" can provide diagnostic information about \"rotor windings fault\".","asset":"electric motor","fault":"rotor windings fault","sensor":"current","conditions":"","question_id":"fsiq-rel-<relation-hash>"}
```

Names retain their original spelling after trimming outer whitespace. Unknown conditions stay blank. The tuple determines `question_id` consistently across both question directions. These diagnostic claims await verification and omit the original multiple-choice ranking of the most relevant option.

Try the first ten claims with the agent.

```bash
python3 -m literature_agent.convert_claims \
  ../../FailureSensorIQ/mcqa_preparation/data/multi_answer.json \
  --output data/failuresensoriq_sample.jsonl --limit 10
python3 -m literature_agent --config examples/config.local.json \
  batch data/failuresensoriq_sample.jsonl --dry-run
```

The default `max_batch=100` requires splitting 470 claims into batches or increasing the limit. The synthetic `config.local.json` dry run demonstrates software behavior only.

### Batch processing and gold-standard evaluation

```bash
.venv/bin/python -m literature_agent --config examples/config.local.json batch examples/claims.jsonl --dry-run
.venv/bin/python -m literature_agent --config examples/config.local.json evaluate examples/evaluation.jsonl --dry-run
```

Batch processing validates the entire list first. Execution is serial by default. Set `batch_workers` to schedule independent items concurrently while retaining separate budgets.
`evaluate` and the pilot preserve evaluation order. The sample evaluation demonstrates the software only.

Each evaluation record has the following format.

```json
{"input":{"claim":"A precise claim","conditions":"Known operating conditions"},"gold":"SUPPORTED","gold_documents":["paper-001"],"gold_evidence":[{"doc_id":"paper-001","sentence_ids":[0]}]}
```

Only the evaluator reads `gold`. The model receives allowlisted claim fields. Metrics include accuracy, three-class macro F1, conclusive coverage, status counts, document recall, evidence sentence precision and recall, and mean latency. Failed runs count as `ERROR` in classification denominators. Dry runs skip model accuracy. Document and sentence metrics require matching human annotations. Missing labels must stay distinct from empty answers.

**Evaluation protocol.** Check retrieval and citations on a small known-answer set, then select human-reviewed FailureSensorIQ relations. Tune prompts and retrieval on development data and keep the test set independent. Group claims by study or equipment to prevent near-duplicate leakage. Align human annotations with normalized corpus `doc_id` values for sentence metrics.

## 6. REST API

```bash
.venv/bin/python -m literature_agent --config examples/config.local.json serve
```

The default address is `http://127.0.0.1:8765`. Setting `LIT_API_TOKEN` requires Bearer authentication on all routes. Non-loopback bindings require a token. This synchronous service targets local research. Public deployment also requires a TLS reverse proxy and access controls.

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Check process and configuration status without testing upstream connectivity |
| POST | `/v1/search` | Retrieve candidate papers |
| POST | `/v1/verify` | Verify one claim |
| POST | `/v1/batch` | Verify a list of claims |
| POST | `/v1/requirements` | Read the native request contract and literature checklist |
| POST | `/v1/prepare` | Collect evidence and build a native request for one relation |
| POST | `/v1/prepare-batch` | Prepare relations with bounded concurrency and return results in input order |
| POST | `/v1/export-simulation` | Export a native simulator request offline |
| GET | `/v1/reports/{run_id}` | Read a saved report |
| GET | `/v1/evidence/{evidence_id}` | Read an evidence card |
| GET | `/v1/runs/{run_id}` | Read execution status and persistent events |

```bash
curl -sS http://127.0.0.1:8765/v1/verify \
  -H 'Content-Type: application/json' \
  -d '{"claim":{"claim":"Broken rotor bars are associated with stator current spectral sidebands at fixed load.","asset":"induction motor","fault":"broken rotor bar","sensor":"stator current","conditions":"fixed load"},"dry_run":true}'
```

If authentication is enabled, add `-H "Authorization: Bearer $LIT_API_TOKEN"`. Use `{"query":"motor bearing vibration"}` for `/v1/search` and `{"claims":[{"claim":"..."}],"dry_run":true}` for `/v1/batch`.

Requests cannot change server model URLs, API keys or corpus paths. Inspect report `status/errors` for execution failures. HTTP 200 alone says nothing about claim validity. HTTP 400 indicates malformed input, 401 unauthorized access, 413 excessive size and 429 a busy server. See `docs/openapi.json` for the full contract.

## 7. MCP interface

Run the official Python MCP SDK v1 over stdio.

```bash
.venv/bin/python -m literature_agent --config examples/config.local.json mcp
```

Available tools include `search_literature`, `verify_claim`, `verify_claims`, `get_simulation_requirements`,
`prepare_simulation`, `prepare_simulation_batch`, `export_simulation_input`, `get_evidence`,
`get_verification_report` and `get_run_trace`. Replace the example absolute paths in the MCP client configuration.

```json
{
  "mcpServers": {
    "failure-literature": {
      "command": "/absolute/path/literature-agent/.venv/bin/python",
      "args": ["-m", "literature_agent", "--config", "/absolute/path/literature-agent/examples/config.local.json", "mcp"],
      "cwd": "/absolute/path/literature-agent"
    }
  }
}
```

Client fields vary by implementation. Consult the client's documentation. This standalone stdio MCP service is separate from REST routes and requires manual registration with other clients or AssetOpsBench repositories.

## 8. Package layout, budgets and compatibility

```text
literature_agent/
  convert_claims.py  Positive multiple-choice mappings to templated JSONL claims
  agent.py           Bounded multi-round retrieval, evidence merging and reports
  runtime.py         Internal tool registry, call events and run state
  planning.py        Deterministic planning for evidence gaps
  models.py          Model protocol, Ollama, Chat Completions and model cache
  sources.py         Search protocol, four sources, concurrency and search cache
  documents.py       Normalization, deduplication, PDF extraction and chunking
  core.py            BM25, prompts, citation checks, legacy verification and reports
  config.py          Configuration validation
  storage.py         SQLite cache, reports and evidence storage
  transport.py       Bounded network requests and public PDF downloads
  evaluation.py      Gold label isolation and metrics
  api.py             REST service
  mcp_server.py      MCP adapter
  legacy.py          Original CLI
  __main__.py        Current CLI and compatibility entry point
```

Defaults include `top_k=5`, `max_queries=3`, `per_source_limit=5`, `max_model_calls=10` (shared across rounds with one synthesis call reserved per round), `chunk_chars=7000`, `chunks_per_document=2`, `max_context_chars=30000`, `workers=3` and `max_batch=100`. Deduplication can reduce query counts below the limits. The agent neither retries indefinitely nor purchases API credits.

Search results default to 24 hours in cache and model responses to seven days. Model keys include identity, full prompt and schema. Full-text keys include the page limit. Context overflow triggers explicit abstention, including for very long sentences or large evidence sets. Model POST requests skip automatic retries to avoid duplicate charges. Some failed GET requests retry twice. External papers may change despite local caching.

Reports retain allowlisted inputs, retrieval traces, source text and hashes, raw model outputs, prompts, per-chunk evidence, synthesis, errors, timing, tokens and costs. Protect excerpts and claim text under your team's data policies. API keys stay outside reports.

Legacy commands remain available.

```bash
.venv/bin/python -m literature_agent --claim 'rotor current' \
  --corpus examples/demo_corpus.jsonl --dry-run --output runs/legacy-demo
```

## 9. Protocol references

- [OpenAI Chat Completions / structured response format](https://developers.openai.com/api/reference/python/resources/chat/subresources/completions/methods/create)
- [Ollama Chat API](https://docs.ollama.com/api/chat)
- [OpenAlex API](https://help.openalex.org/api/)
- [Semantic Scholar API](https://api.semanticscholar.org/api-docs/)
- [arXiv API manual](https://info.arxiv.org/help/api/user-manual.html)
- [MCP Python SDK v1](https://github.com/modelcontextprotocol/python-sdk/tree/v1.x)

## Repository contents

This directory contains source, tests, example configurations and documentation. Keep virtual environments, credentials, full paper corpora and local run outputs outside Git. Local execution creates the documented `runs/` paths. Historical files referenced by the validation record are separate from the packaged experiments below. The outer `literature_agent/` directory is the project and the inner directory is the Python package.

## Reporting and recorded experiments

- [English workflow and presentation notes](workflow.md)
- [SciFact development pilot: results, errors and reproduction](experiments/scifact_pilot_2026-10-29/README.md)
- [Download the experiment snapshot](experiments/scifact_pilot_2026-10-29.zip)

The recorded run contains 12 development claims × 4 methods. It is not held-out evaluation or evidence of industrial-domain accuracy.
