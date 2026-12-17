# FailureSensorIQ Literature Agent

The agent checks a specific claim about an asset, fault and sensor. It retrieves papers, extracts evidence and links each quotation to source sentences. Use `verify` for a literature verdict or `prepare` to collect evidence and build a [pump simulator](../pump_simulator/README.md) request.

## Run an offline example

Use Python 3.11 or later. From the repository root, install the optional PDF and MCP dependencies and activate the environment for the commands below.

```bash
cd literature_agent
python3.11 -m venv .venv
.venv/bin/python -m pip install -e '.[all]'
```

```sh
source .venv/bin/activate
```

```bash
.venv/bin/python -m literature_agent --config examples/config.local.json verify \
  'A broken rotor bar is associated with stator current spectral sidebands at fixed load.' \
  --asset 'induction motor' --fault 'broken rotor bar' \
  --sensor 'stator current' --conditions 'fixed load' --dry-run
```

The local corpus contains synthetic examples. A dry run checks retrieval and always returns `INCONCLUSIVE`. Paths in a configuration file resolve relative to that file. Each run writes a SQLite record and JSON and Markdown reports under `data_dir`.

```bash
.venv/bin/python -m literature_agent --config examples/config.local.json doctor
.venv/bin/python -m unittest discover -s tests -v
```

The doctor command checks local configuration and corpus loading. It does not contact external services.

## Prepare a pump case

Inspect both the simulator contract and the evidence checklist without invoking a model or opening a database.

```bash
python3 -m literature_agent requirements \
  --asset pump --fault 'bearing wear' --sensor temperature
```

Prepare the same relation with an explicit demonstration configuration. The selection uses severity 3, the primary variant, OP05, 25 °C and the nominal scenario. Omit the configuration to see which choices are missing.

```bash
python3 -m literature_agent --config examples/config.local.json prepare \
  --asset pump --fault 'bearing wear' --sensor temperature \
  --simulation-config examples/simulation.case-selection.json --dry-run > preparation.json
```

Export a saved preparation report or requirements file offline. The output path must be new. You can omit the selection file if the report already contains all required choices. Export rejects invalid values, unresolved choices and conflicting faults.

```bash
python3 -m literature_agent export-simulation preparation.json \
  --simulation-config examples/simulation.case-selection.json --output simulator-input.json
```

Example exported request with a caller-supplied identifier. Use a fresh identifier for each run or let the exporter generate one.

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

From the simulator directory in MATLAB, supply the absolute path to the exported file.

```matlab
addpath('src');
r = v8_run('/absolute/path/simulator-input.json');
```

### Read the handoff

A preparation report uses `simulation-preparation-v2` and a `simulation-requirements-v2` checklist. A dry run can produce a valid request while the evidence remains incomplete.

| Field | Interpretation |
|---|---|
| `requirements.required_inputs` | Native case fields. The simulator loads registered parameters from a scenario or healthy seed. |
| `requirements.evidence_plan` | Sensor-specific parameters, missing evidence and follow-up queries. Extracted values stay in the evidence record. |
| `simulation_handoff.simulator_input` | Complete schema 3.0 request, or null. Inspect `request_template` and `missing` for unresolved choices. |
| `request_valid`, `inputs_complete` | The request passes interface checks. The solver has yet to run. |
| `parameters`, `evidence`, `missing_evidence` | Physical quantities, source locations and outstanding gaps. |
| `evidence_complete`, `evidence_ready` | Field completeness and whether evidence checks have cleared. |
| `ready_to_simulate` | Requires a valid request and cleared evidence checks. Draft rules, synthetic sources, conflicts or execution errors can block readiness. |
| `observation` | Paths and units for `outputs.*` and `relation_features.PAxxx.feature`. |
| `contract`, `selection_provenance` | Source revision, hashes and the origin of each selection. |

The adapter never rounds a literature value to the nearest severity, operating point or scenario. A sentence reporting 5 mm cannot support 5 m. Zero is valid, booleans and NaN are invalid, and ranges retain their endpoints. Review tables, applicability and conflicts across studies manually.

The [native schema](literature_agent/rules/simulator_input.schema.json) and [contract](literature_agent/rules/simulator_contract.json) pin the mappings, nine operating points, 45 scenarios and source hashes. The draft [pump checklist](literature_agent/rules/pump.json) only controls evidence collection. A custom `requirements_path` cannot change request validation. Always check the returned path, range and feature status.

### Python interface

With a configured `LiteratureAgent` instance named `agent`:

```python
from literature_agent.simulator import export_simulator_input
relation = {"asset": "pump", "fault": "bearing wear", "sensor": "temperature"}
selection = {"severity": 3, "variant": "primary", "op": 5, "ambient_C": 25, "scenario_id": "NOM"}
plan = agent.requirements(relation, simulation_config=selection)
report = agent.prepare_simulation(relation, dry_run=True, simulation_config=selection)
request = export_simulator_input(report)
```

## How verification works

The agent generates neutral queries, searches local files or arXiv, OpenAlex and Semantic Scholar, merges duplicate records and ranks them with BM25. It retains source aliases and optional study groups. Separate papers may describe the same experiment.

The model extracts evidence from sentence-level chunks. The agent checks document and sentence IDs and reconstructs quotations from source text before synthesis. A matching quotation establishes traceability. Scientific interpretation and causal scope still require review.

- `SUPPORTED` and `REFUTED` require applicable evidence. Missing evidence, conflicting findings or mismatched conditions can yield `INCONCLUSIVE`.
- Retrieval, model or citation failures produce `partial_error` and block a definitive verdict. Full-text failures can fall back to a labeled abstract. Metadata alone cannot serve as evidence.
- Follow-up queries use English rules for missing evidence and conditions. Earlier counterexamples survive reranking. The internal tool registry restricts which operations can run.
- The default limits per claim are three rounds, eight total queries and ten model attempts. A cache hit consumes an attempt without adding token charges. Set `max_search_rounds` to 1 for the [baseline](examples/config.baseline.json).

### Inspect a run

Replace `RUN_ID` with the saved identifier. The HTTP example requires the local service.

```bash
.venv/bin/python -m literature_agent --config examples/config.local.json trace RUN_ID
curl http://127.0.0.1:8765/v1/runs/RUN_ID
```

Schema 3 reports include `rounds`, `round_syntheses`, `stop_reason` and `trace_id`. SQLite stores ordered events and checkpoints for diagnosis. An interrupted process may leave a running status. The agent does not automatically resume it.

| Stop reason | Meaning |
|---|---|
| `conclusive_evidence` | A decision survived cross-round conflict checks. |
| `dry_run` | Retrieval only. |
| `no_new_documents`, `no_new_queries` | No additional material or query was available. |
| `round_limit`, `query_budget`, `model_budget` | A configured limit stopped the search. |
| `execution_error`, `search_error` | The run failed and the agent abstained. |

## Configure a model

For Ollama, set the installed model name in `examples/config.ollama.json`. The backend uses nonstreaming requests to `/api/chat` with a JSON schema.

```bash
.venv/bin/python -m literature_agent --config examples/config.ollama.json verify \
  'A broken rotor bar is associated with stator current spectral sidebands at fixed load.'
```

For a Chat Completions endpoint, edit `examples/config.online.json`. The adapter appends `/chat/completions` to the base URL.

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

```bash
export LIT_MODEL_API_KEY='your-key'
.venv/bin/python -m literature_agent --config examples/config.online.json verify \
  'Bearing damage increases measured vibration under the stated operating conditions.' \
  --asset 'induction motor' --fault 'bearing damage' --sensor 'accelerometer'
```

Keep credentials in the environment. The program does not load `.env` automatically. Online calls may incur charges. Use `LIT_MODEL`, `LIT_MODEL_BACKEND` and `LIT_MODEL_BASE_URL` to override settings. If strict schemas are unavailable, select `json_object` or `none` explicitly. Local validation still applies.

Cost estimates require token counts and both per-million prices. Unknown usage or cost remains null. Cached results preserve `original_usage`. Search and model caches default to 24 hours and seven days respectively. Model requests are never automatically retried. Reports include prompts, excerpts, hashes and raw model outputs. Treat them as research data.

### Compare model configurations

The Luna and Sol single-round examples allow two queries, three papers, one chunk per paper and four attempts per claim. The multiround Sol example allows three rounds, six total queries and twelve attempts with early stopping. [Generate the sample](#convert-failuresensoriq-questions) before running these paid examples with credentials exported.

```bash
python3 -m literature_agent --config examples/config.openai.luna.json \
  batch data/failuresensoriq_sample.jsonl
```

```bash
python3 -m literature_agent --config examples/config.openai.sol.multiround.json \
  batch data/failuresensoriq_sample.jsonl
```

### Add a model adapter

Implement `your_model_call` to return schema-compliant JSON text and token counts. Change the cache identity whenever model settings change. The legacy `.complete(messages)` interface remains available.

```python
from literature_agent.models import Completion
from literature_agent.agent import LiteratureAgent
from literature_agent.config import Settings

class MyModel:
    model = "my-model"
    identity = "my-model-version-and-settings-v1"  # Update when settings change.

    def generate(self, messages: list[dict], schema: dict) -> Completion:
        # Return JSON text from your backend.
        # Validate against the supplied schema.
        text, input_tokens, output_tokens = your_model_call(messages, schema)
        return Completion(text, {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost_usd": None,
        })

agent = LiteratureAgent(Settings.load("examples/config.local.json"), model=MyModel())
result = agent.verify({"claim": "Your precise claim", "conditions": "Your conditions"})
```

## Add source material

```bash
.venv/bin/python -m literature_agent --config examples/config.local.json search 'motor rotor stator current'
```

Set `fetch_fulltext` to enable size- and page-limited downloads from public HTTPS links. The reader requires a text layer. Review two-column PDFs manually. PDF pages start at one and sentence indices at zero.

```bash
.venv/bin/python -m literature_agent ingest /absolute/path/paper.pdf \
  --title 'Actual paper title' --url 'https://doi.org/actual-doi' \
  --output /absolute/path/paper.jsonl
```

Add the new JSONL file to `corpus_paths`. UTF-8 text and SciFact-style abstract arrays are also supported. A local record looks like this:

```json
{"id":"paper-001","title":"Actual title","url":"https://...","doi":"10.x/...","text_source":"abstract","sentences":["Exact sentence one.","Exact sentence two."],"synthetic_demo":false,"study_group":"optional-manually-curated-study-id"}
```

To add a provider, implement `SearchProvider.search(query, limit)` and inject it via `LiteratureAgent(..., providers=[...])`.

## Batch processing and evaluation

```bash
python3 -m literature_agent --config examples/config.batch.local.json prepare-batch \
  examples/pump_relations.jsonl --dry-run \
  --simulation-config examples/simulation.case-selection.json
python3 -m literature_agent --config examples/config.local.json batch \
  examples/claims.jsonl --batch-workers 4 --dry-run
```

The agent validates the batch before starting and returns results in input order. All relations share the execution selection and must have distinct run IDs. Each result is saved separately. On an unexpected exception, workers finish active tasks before the error propagates.

| Setting | Default | Scope |
|---|---:|---|
| `batch_workers` | 1 | 1–16 concurrent relations per batch |
| `max_search_concurrency` | 8 | 1–64 provider and PDF calls per agent |
| `max_model_concurrency` | 8 | 1–64 model calls per agent, excluding callers waiting on identical requests |
| `workers` | 3 | Within-search parallelism and REST admission |
| `max_batch` | 100 | Maximum batch size |

Reuse one agent to share limits and caches. Custom adapters must support concurrent calls. See [performance measurements](benchmarks/README.md) and the [80-relation scaling study](benchmarks/STRONG_SCALING.md) for separate dry-run and simulated-latency results.

### Convert FailureSensorIQ questions

Place the upstream FailureSensorIQ checkout beside this repository. The converter selects positive targets from both directions of the relevance questions, rejects negative question types and deduplicates triples in first-seen order. The recorded 229 source records produced 470 claims. Missing conditions stay empty. Split large runs into batches or adjust `max_batch`.

```bash
python3 -m literature_agent.convert_claims \
  ../../FailureSensorIQ/mcqa_preparation/data/multi_answer.json \
  --output data/failuresensoriq_claims.jsonl
```

For a ten-claim sample:

```bash
python3 -m literature_agent.convert_claims \
  ../../FailureSensorIQ/mcqa_preparation/data/multi_answer.json \
  --output data/failuresensoriq_sample.jsonl --limit 10
python3 -m literature_agent --config examples/config.local.json \
  batch data/failuresensoriq_sample.jsonl --dry-run
```

### Evaluate labeled claims

```bash
.venv/bin/python -m literature_agent --config examples/config.local.json batch examples/claims.jsonl --dry-run
.venv/bin/python -m literature_agent --config examples/config.local.json evaluate examples/evaluation.jsonl --dry-run
```

```json
{"input":{"claim":"A precise claim","conditions":"Known operating conditions"},"gold":"SUPPORTED","gold_documents":["paper-001"],"gold_evidence":[{"doc_id":"paper-001","sentence_ids":[0]}]}
```

Only the evaluator reads gold fields. Metrics include accuracy, macro F1, decision coverage, status counts, document recall, sentence precision and recall, and latency. Execution errors count against accuracy. Dry runs omit model accuracy. Retrieval metrics require annotations.

## REST API

```bash
.venv/bin/python -m literature_agent --config examples/config.local.json serve
```

The default address is `http://127.0.0.1:8765`. Setting `LIT_API_TOKEN` requires a bearer token on every route and is mandatory for non-loopback bindings. Use access controls and TLS for external deployments. See the [OpenAPI specification](docs/openapi.json).

| Method | Routes | Purpose |
|---|---|---|
| GET | `/health` | Local process and configuration checks |
| POST | `/v1/search`, `/v1/verify`, `/v1/batch` | Search or verify claims |
| POST | `/v1/requirements`, `/v1/prepare`, `/v1/prepare-batch` | Inspect requirements and prepare relations |
| POST | `/v1/export-simulation` | Export a native request offline |
| GET | `/v1/reports/{run_id}`, `/v1/evidence/{evidence_id}`, `/v1/runs/{run_id}` | Retrieve reports, evidence and traces |

```bash
curl -sS http://127.0.0.1:8765/v1/verify \
  -H 'Content-Type: application/json' \
  -d '{"claim":{"claim":"Broken rotor bars are associated with stator current spectral sidebands at fixed load.","asset":"induction motor","fault":"broken rotor bar","sensor":"stator current","conditions":"fixed load"},"dry_run":true}'
```

For authenticated requests add `-H "Authorization: Bearer $LIT_API_TOKEN"`. Inspect `status` and `errors` even on HTTP 200. The service returns 400 for malformed input, 401 for unauthorized requests, 413 for oversized bodies and 429 when busy.

## MCP over stdio

```bash
.venv/bin/python -m literature_agent --config examples/config.local.json mcp
```

Available tools include `search_literature`, `verify_claim`, `verify_claims`, `get_simulation_requirements`, `prepare_simulation`, `prepare_simulation_batch`, `export_simulation_input`, `get_evidence`, `get_verification_report` and `get_run_trace`. Replace the example paths with absolute paths for your checkout.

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

## Legacy CLI and references

```bash
.venv/bin/python -m literature_agent --claim 'rotor current' \
  --corpus examples/demo_corpus.jsonl --dry-run --output runs/legacy-demo
```

- [OpenAI Chat Completions / structured response format](https://developers.openai.com/api/reference/python/resources/chat/subresources/completions/methods/create)
- [Ollama Chat API](https://docs.ollama.com/api/chat)
- [OpenAlex API](https://help.openalex.org/api/)
- [Semantic Scholar API](https://api.semanticscholar.org/api-docs/)
- [arXiv API manual](https://info.arxiv.org/help/api/user-manual.html)
- [MCP Python SDK v1](https://github.com/modelcontextprotocol/python-sdk/tree/v1.x)

## Reporting and recorded experiments

- [Worked examples from claim to evidence](dataflow-note.en.md)
- [English workflow and presentation notes](workflow.md)
- [SciFact development pilot: results, errors and reproduction](experiments/scifact_pilot_2026-10-29/README.md)
- [Download the experiment snapshot](experiments/scifact_pilot_2026-10-29.zip)
