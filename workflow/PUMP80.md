# Pump80 integration

This entry point evaluates the 80 fixed questions against the same candidate
paper IDs and archived MCP relations as the December 16 run. It requires the
local evidence snapshot in `local_runs/pump80_joint_20261216` (manifest plus
per-question literature reports). The reports supply the retrieved documents
only. Their answers and the reference labels never enter the model prompts.
Raw PDFs, derived texts, model weights and local databases stay out of Git.

For historical comparisons, first [download the baseline records](evaluations/README.md#verify-the-results).

## Preparation and checks

From the repository root, use the workflow virtual environment.

```sh
source .venv-workflow/bin/activate
python -m workflow.acquire_pump
python -m workflow.alternate_papers
python -m workflow.preflight_pump
python -m unittest discover -s workflow/tests
```

The acquisition steps reuse saved paper records. The second checks alternate
open-access locations. PDF parsing is limited to 200 pages, without OCR.
Preflight compares all 80 claims and simulation settings with the archive,
checks the exact evidence pairs, sentence IDs and PDF page references, then
runs both Verify and Prepare without inference. Prepare checks a nominal
L3 OP05 request at 25 °C. Valid JSON alone never authorizes simulation.

## Execution

For the GPU server, use a separate Python environment. The L4 setup used
Python 3.12, vLLM 0.31.0 and CUDA 13.0 wheels. Install matching Python
development headers and a C++ toolchain before first launch. On Ubuntu the
packages are `python3.12-dev` and `build-essential`. Start `workflow/serve_l4.sh`.
It listens only on loopback. Run the following in the client environment on
the same host. An SSH localhost tunnel works for a separate client.

```sh
./workflow/run_pump80.sh
python -m workflow.compare_pump cloud_expanded
python -m workflow.compare_pump cloud_abstract
```

The script runs two Verify batches with four workers each, then runs live
Prepare independently with eight workers and four model slots.
The comparison uses the December 16 result files under `workflow/evaluations`.
Use a new name for each run. Omitting the endpoint uses local Ollama with
Qwen3-4B and a single inference slot. Choose `--prepare skip` to time Verify
separately. The independent Prepare branch never changes a Verify vote.

* Xuanyi Zhang's LocalSearch scores the frozen pair and indexes the extracted
  PDF passages. Up to 6,500 characters of ranked text per PDF go to Verify.
  Missing PDFs fall back to abstracts. This is retrieval over full documents,
  not a claim that every page was passed through the LLM. The agent retains
  SQLite connection reuse and identical-request coalescing. A fresh storage
  directory isolates each run. Index checks populate the query cache.
* Shi Chen's batch and prepare_batch bound concurrent work. The number of
  workers and inference slots is recorded. The model-only citation scope
  decision does not establish physical applicability.
* Tianhe Gu's document-first ordering is applied at the HTTP boundary.
  The report stores the original messages and a digest of the sent messages
  with the documents first. The schema constrains citation IDs to those
  supplied. vLLM prefix counters are sampled around Verify. They cover
  the server, so use an isolated instance. Response memoization is distinct.
* Use `--shared-fft` with `workflow.run run --simulation matlab` for new native
  waveforms on a POSIX host. The launcher uses the shared X/Y spectrum feature
  extractor and records its digest. MCP lookups contain precomputed features.
  They cannot exercise the raw waveform FFT or its file scheduler.

The agreement score compares conditional decisions with existing dataset labels.
Errors and abstentions remain in the denominator. The model, prompts, candidate
retrieval, hardware and concurrency differ from the historical run. This is a
workflow comparison, not an isolated estimate of prefix caching speedup.

## Same-model control

Stop the optimized server after its batches finish. In the GPU environment,
start a new server with the same model and limits using
`bash workflow/serve_l4.sh --control`. Confirm the process received
`--no-enable-prefix-caching`. Use a dedicated endpoint with no other clients.
Run from the same snapshot in the workflow environment.

```sh
python -m workflow.pump_batch expanded --name cloud_control --workers 1 --control --vllm http://127.0.0.1:8000/v1 --prepare skip
python -m workflow.compare_pump cloud_control
```

Control uses the original BM25 scan on every request, separate SQLite
connections for store operations, no model response cache, one serial
Verify call at a time and no prefix reuse. Both arms keep document order,
prompt layout, schema, decoding parameters and the simulation archive fixed.
This measures the bundle. It cannot attribute a fraction to each contributor.
Prepare is independent and excluded from both elapsed times. Its live
parameter probe is capped at four candidates per passage and two calls per
relation. It cannot establish complete parameter coverage.

When a VM must restart, preserve the entire partial control directory.
Restart the same server with caching disabled, then repeat the original
control command with `--resume-control`. The runner checks the configuration,
archive and saved decisions before continuing. The timer includes the new
preflight but excludes time offline and model loading.

With the original optimized stdout in `optimized.log`, generate the paired
data after running both comparisons.

```sh
python -m workflow.ablation_pump local_runs/integrated/cloud_control local_runs/integrated/paired optimized.log
```
