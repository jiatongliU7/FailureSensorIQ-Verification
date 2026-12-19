# HPML Final Project: Verified FailureSensorIQ

> **Course:** COMS 6998 High Performance Machine Learning, Columbia University
> **Semester:** Fall 2026
> **Instructor:** Dr. Kaoutar El Maghraoui

[Set up the environment](#61-environment) · [Run a live OP05 check](#live-local-inference-with-ollama) · [Verify the 2.65× result](#66-quickstart-headline-result)

---

## Team Information

**Team ID:** 38

| Member | UNI | GitHub | Primary Contribution |
|---|---|---|---|
| Pengyu You | py2304 | [@YouPengyu](https://github.com/YouPengyu) | Physics-based simulation, cloud experiments, MCP service and surrogate modeling |
| Xuanyi Zhang | xz3588 | [@JoyE-0705](https://github.com/JoyE-0705) | Parallel FFT processing, workload-aware scheduling and retrieval optimization |
| Tianhe Gu | tg3039 | [@CsEgir](https://github.com/CsEgir) | Literature verification, citation validation and LLM inference optimization |
| Shi Chen | cs4797 | [@chen172225](https://github.com/chen172225) | Simulation input preparation, parameter extraction and strong scaling |
| Jiatong Liu | jl7751 | [@jiatongliU7](https://github.com/jiatongliU7) | System integration, joint verification and end-to-end evaluation |

### Contribution Statements

- **Pengyu You:** Pengyu built the [MATLAB pump simulator](pump_simulator/src/) and [MCP service](pump_mcp/server.py) and ran simulation cases on Google Cloud. Across steps 01–02 and 05–08, Pengyu also [compared surrogate models](surrogate/round2/experiment.py) on prediction error and inference latency.
- **Xuanyi Zhang:** Xuanyi [parallelized FFT processing and scheduled longer files first](simulation_optimization/benchmark.py), achieving a 3.72× speedup over serial NumPy. Xuanyi also [indexed the abstracts for BM25 retrieval](literature_agent/literature_agent/index.py), speeding up searches by 13.03× after setup, and built the W&B dashboard. This work spanned steps 01–08.
- **Tianhe Gu:** Tianhe developed the [literature verification agent and citation checks](literature_agent/literature_agent/). Across steps 01–08, Tianhe [evaluated prefix caching](literature_agent/hpml%20work/analyze_l4.py) over 960 verification attempts on an NVIDIA L4 and [analyzed GPU kernel traces](workflow/l4_profile/analyze.py).
- **Shi Chen:** Shi implemented [parameter extraction and simulator input preparation](literature_agent/literature_agent/preparation.py). Shi added bounded parallel execution and [measured batch processing time](literature_agent/benchmarks/strong_scaling.py) as the worker count increased from one to eight. This work spanned steps 01–08.
- **Jiatong Liu:** Jiatong [combined literature and simulation verdicts](workflow/judge.py) and [automated the verification workflow](workflow/auto.py). For steps 01, 05 and 07–08, Jiatong added [regression tests](workflow/tests/) and [benchmarked 80 pump claims](workflow/evaluations/2026-12-17-pump80-l4/). The combined optimizations increased throughput 2.65×, and verdicts matched for all 73 claims that completed in both runs.

## Submission Links

| Item | Link |
| --- | --- |
| GitHub repository | [FailureSensorIQ-Verification](https://github.com/jiatongliU7/FailureSensorIQ-Verification) |
| Experiment-tracking dashboard (public) | [W&B results report](https://forge.coreweave.com/wandb/joey0705-columbia-university/hpml-failuresensoriq/reports/FailureSensorIQ-HPML-results--VmlldzoxODQ1MDYzMw==) |
| Final report | [`deliverables/Team38_HPML_Final_Report.pdf`](deliverables/Team38_HPML_Final_Report.pdf) |
| Final presentation | [`deliverables/Team38_HPML_Final_Presentation.pdf`](deliverables/Team38_HPML_Final_Presentation.pdf) |

---

## 1. Problem Statement

Which sensors can detect a pump fault under specified operating conditions?
We checked 80 claims across eight faults and ten sensors against published research and simulated readings.
We optimized inference and retrieval to reduce the time spent searching the same papers, processing shared prompts and waiting for model responses.
The experiments measured both runtime and agreement between verification decisions.

---

## 2. Model and Setup

- **Model:** Qwen2.5-7B-Instruct, BF16.
- **Framework:** The [prefix cache study](literature_agent/hpml%20work/README.md) used Python 3.10, vLLM 0.31.0 and PyTorch 2.13.0+cu132. The separate [Pump80 server](workflow/PUMP80.md) used Python 3.12 and vLLM 0.31.0 with CUDA 13.0 wheels.
- **Dataset:** [FailureSensorIQ](https://huggingface.co/datasets/ibm-research/FailureSensorIQ), Apache-2.0. The [pump subset](literature_agent/hpml%20work/pump80.jsonl) contains 80 claims.
- **Changes from the upstream implementation:** We varied prompt order and prefix caching. The integrated workflow also changed retrieval, storage and request scheduling.
- **Hardware:** One NVIDIA L4 for each inference benchmark. CPU benchmarks and the H100 scaling study used separate systems.

---

## 3. Baseline, Bottleneck and Optimizations

- **Baseline:** The [serial Pump80 run](workflow/evaluations/2026-12-17-pump80-l4/) took 3,534.05 s for 80 claims. The separate [document-first cache experiment](literature_agent/hpml%20work/README.md) averaged 68.31 s per claim with caching off.
- **Bottleneck:** The [L4 trace](https://github.com/jiatongliU7/FailureSensorIQ-Verification/blob/faa1c11bf945f146f01eac1a9af340acf2b1bc4e/workflow/BENCHMARK.md) attributes 95.6% of GPU kernel time to decoding in one uncached 64-token run (slide 11). The cache study held the prompt order fixed within each comparison and measured both time to first token and total time per claim.

| Hypothesis | Optimization | Predicted effect | Measured effect |
| --- | --- | --- | --- |
| Workers can process vibration files independently. | Eight SciPy workers with one FFT thread each, longest files first | 71.8% less time in run 1 | [73.1–75.2% less time in runs 2–3](simulation_optimization/results/runs.csv) |
| One long file can keep a worker busy after others finish. | Schedule large files first from a shared queue | 9.0% less time in run 1 | [16.3–20.4% less time in runs 2–3](simulation_optimization/results/runs.csv) |
| Repeated searches scan the same abstracts. | Index 5,183 abstracts and score matching documents | 80.1% less time in run 1 | [80.8–81.2% less time in runs 2–3, including setup](literature_agent/benchmarks/README.md) |
| Placing the paper first lets vLLM reuse a shared prefix. | Enable prefix caching with document-first prompts | Earlier first token | [70.3% lower mean time to first token](literature_agent/hpml%20work/README.md) |

[Slide 7](deliverables/Team38_HPML_Final_Presentation.pdf) uses run 1 as a retrospective estimate for runs 2 and 3 on the same inputs. The cache comparison on slide 10 has no recorded numerical prediction.

The [Pump80 benchmark](workflow/evaluations/2026-12-17-pump80-l4/) changed several settings together. Both runs used the same L4, Qwen2.5-7B-Instruct, document-first prompts, two fixed papers per claim and the same Pump MCP archive at L3 and 25 °C. All 80 retrieved text digests matched.

| Verify component | Serial control | Optimized |
|---|---|---|
| Literature retrieval | Recompute BM25 for each search | Precomputed postings and a local query cache |
| SQLite | New connection per operation | Reuse a connection within a request |
| Scheduling | One claim and one inference slot | Groups of four claims and four inference slots |
| vLLM prefix cache | Off | On, 33.04% of queried prefix tokens hit |
| Model response cache | Off | Enabled, zero hits |

Pump80 queried stored simulation features. Its timer excluded paper downloads, model startup, VM downtime and Prepare. Neither run processed raw vibration signals, trained a surrogate or launched MATLAB.

---

## 4. Results Summary

| Metric | Baseline | Optimized | Change | Source (run or file) |
| --- | --- | --- | --- | --- |
| Pump80 active time | 3,534.05 s | 1,335.84 s | −62.2% | [Paired records](workflow/evaluations/2026-12-17-pump80-l4/) |
| Pump80 attempts per minute | 1.36 | 3.59 | 2.65× using unrounded times | [Timing records](workflow/evaluations/2026-12-17-pump80-l4/) |
| Agreement with dataset labels | 34/80 | 34/80 | Unchanged | [Verdicts](workflow/evaluations/2026-12-17-pump80-l4/) |
| Decisive answers | 46/80 | 47/80 | +1 | [Verdicts](workflow/evaluations/2026-12-17-pump80-l4/) |
| Execution errors | 7 | 6 | −1 | [Error analysis](workflow/evaluations/2026-12-17-pump80-l4/) |
| Document-first time to first token | 999.3 ms | 296.6 ms | −70.3% | [L4 logs](literature_agent/hpml%20work/README.md) |
| Document-first time per claim | 68.31 s | 64.99 s | −4.86% | [L4 logs](literature_agent/hpml%20work/README.md) |

**Measurement method:** [Pump80](workflow/evaluations/2026-12-17-pump80-l4/) measured active wall time once per configuration. The optimized service ran first after probe requests. The serial control started fresh and resumed after claim 48. The [cache study](literature_agent/hpml%20work/README.md) timed three passes of 80 claims per setting after server initialization, with no client warm-up. It measured the first streamed token per request and divided total wall time by all 240 attempts per setting.

**Headline result (one sentence):** On one L4, the [combined optimizations](workflow/evaluations/2026-12-17-pump80-l4/) increased throughput 2.65× for 80 attempts, with 34 label matches in each run.

### Component experiments in the presentation

Each row uses its own baseline. The slide numbers refer to the [team presentation](deliverables/Team38_HPML_Final_Presentation.pdf). The speedups cannot be multiplied.

| Slide | Experiment and workload | Baseline → comparison | Reported result and check |
|---|---|---|---|
| 7 | [FFT](simulation_optimization/README.md), 57 records | Serial NumPy → eight SciPy processes, longest files first | 19.39 → 5.21 s, **3.72×**. All 35,611,172 complex bins matched. |
| 8 | [Scheduling](simulation_optimization/results/runs.csv), eight processes | Static blocks → longest files first | 5.87 → 5.21 s, **11.1% less time**. Both use eight processes. |
| 9 | [BM25](literature_agent/benchmarks/README.md), 12 SciFact queries over 5,183 abstracts | Full scan → indexed search | 5.121 → 0.393 s, **13.03×** after setup and **5.15×** including startup. Zero first-pass query-cache hits. |
| 9 | [Offline Prepare](literature_agent/benchmarks/README.md), 80 synthetic pump inputs | Baseline → optimized after startup | 9.651 → 2.247 s, **4.30×**. No live inference. |
| 10–12 | [Verify](literature_agent/hpml%20work/README.md), L4, document first | Prefix cache off → on | First token 999.3 → 296.6 ms (**70.3% less**). Mean claim time 68.31 → 64.99 s (**4.86% less**). All 206 jointly completed pairs agreed. |
| 13 | [OP05](https://github.com/jiatongliU7/FailureSensorIQ-Verification/blob/faa1c11bf945f146f01eac1a9af340acf2b1bc4e/workflow/BENCHMARK.md), Apple M5, Qwen3-4B | Cache off → on for one repeated L1 claim | 15.955 → 14.443 s, **9.48% less time**. All eight verdicts were inconclusive. |
| 14 | [Surrogate](surrogate/runs/v111_round2/SUMMARY.md), 63 held-out L2 cases | Fastest network → interpolation | Mean NRMSE fell from 0.2422 to 0.1517. Latency rose from 14.16 to 112.72 μs per prediction. |
| 17 | Prepare, [16 relations on one H100](https://github.com/jiatongliU7/FailureSensorIQ-Verification/blob/4991f5ae4016f6e72e03ed991eb3310a24db3be0/deliverables/final-report-draft/data/prepare-summary.csv) | One → eight workers, three trials per setting | Median 661.3 → 121.6 s, **5.44×**. None of the 192 attempts qualified for simulation. |
| 20 | [Envelope extraction](simulation_optimization/README.md), two axes | Separate spectra → shared spectrum | **1.99×** median paired speedup. All six peaks matched. |

**Prepare evidence.** The linked H100 summary at revision `4991f5a` reports batch medians and ranges. [Slide 17](deliverables/Team38_HPML_Final_Presentation.pdf) reports 576 model requests across 12 batches. The speedup measures time to process the attempts. The repository does not include individual H100 request logs. The [published scaling records](literature_agent/benchmarks/STRONG_SCALING.md) cover local checks and simulated I/O. The [7.16× result](literature_agent/benchmarks/strong_scaling_results/summary.csv) uses simulated waits.

### Supplementary experiment: expanding literature coverage

[Adaptive run records](workflow/evaluations/2026-12-17-wide80/) · **Why did the adaptive run take 74m 10s?** It processed the same 80 claims with a larger reading workload. Model call attempts rose from 235 to 828 (**3.52×**), and active time rose from 22m 16s to 74m 10s (**3.33×**). Indexed retrieval, four concurrent Verify workers, document-first prompts and prefix caching stayed enabled.

| Literature workload | Fixed, optimized | Adaptive, first run |
|---|---:|---:|
| Papers selected per claim | 2 | 5 initially, then 5 more for 58 claims |
| Claims with article body passages | 57/80 | 80/80 |
| Errors | 6 | 16 |
| Label matches across all attempts | 34/80 | 26/80 |
| Label matches among the same 58 completed claims | 26/58 | 24/58 |

[Adaptive retrieval](workflow/evaluations/2026-12-17-wide80/) started with 25 candidates per claim and searched prefetched reserves when more evidence was needed. The model read selected passages or abstracts. The run used another L4 instance and changed sources, ranking and extraction rules. These changes prevent attributing the timing difference to paper count alone.

[Recovery of the 16 errors](workflow/evaluations/2026-12-17-wide80/retry16/) took an additional 12m 45s. The other 64 outcomes stayed unchanged. The merged results had 50 decisive answers, 30 inconclusive answers and no execution errors. Label agreement was **34/50 among decisions** and **34/80 across all attempts**. The revised prompt was tested only on the 16 failures.

The simulation results apply to the modeled operating conditions. The dataset labels do not provide independent physical validation.

---

## 5. Repository Structure

```text
.
├── README.md
├── LICENSE                  # MIT license for original team code
├── requirements.txt         # CPU verification environment
├── scripts/                 # Rebuild figures and verify released results
├── workflow/                # Joint verification, evaluations and tests
├── literature_agent/        # Verify, Prepare and retrieval benchmarks
├── pump_mcp/                # Archived sensor readings and relation lookups
├── pump_simulator/          # MATLAB model, protocols and examples
├── simulation_optimization/ # Signal processing benchmarks
├── surrogate/               # Surrogate training and evaluation
└── deliverables/            # Final report and presentation PDFs
```

Each module keeps its source and settings together. The [workflow runner](workflow/run.py) reads the [OP05 claim](workflow/op05_unbalance_archive.json) and a model configuration such as [ollama.auto.json](workflow/ollama.auto.json). The [literature agent](literature_agent/literature_agent/) and [MATLAB simulator](pump_simulator/src/) have separate source directories.

---

## 6. How to Reproduce

### 6.1 Environment

```bash
git clone https://github.com/jiatongliU7/FailureSensorIQ-Verification.git
cd FailureSensorIQ-Verification
python3 -m venv .venv-workflow
.venv-workflow/bin/python -m pip install -r requirements.txt
```

**Requirements:** Python 3.11 or 3.12, Matplotlib 3.11.2 (pinned in `requirements.txt`), Bash and curl for CPU verification. The local OP05 demo can run on a Mac with Ollama. Repeating the L4 benchmark requires a separate [GPU environment](workflow/PUMP80.md).

### 6.2 Data

The [L4 logs](literature_agent/hpml%20work/metrics/) are in the repository. The quickstart downloads the [Pump80 archive](https://github.com/jiatongliU7/FailureSensorIQ-Verification/releases/tag/pump80-data-v1) and verifies its SHA-256 checksum. See the [manual download instructions](workflow/evaluations/README.md#verify-the-results) for offline preparation.

### 6.3 Baseline and Optimized Runs

Section 6.6 checks both recorded configurations. Fresh Pump80 inference requires the original private evidence snapshot, which the release excludes. The [fixed-candidate protocol](workflow/PUMP80.md) documents server setup and batch execution. The [serial and optimized settings](workflow/evaluations/2026-12-17-pump80-l4/) define the comparison.

| Experiment | Measurements | Records |
|---|---|---|
| L4 prefix caching | [Configuration and four settings](literature_agent/hpml%20work/README.md) | [Attempt logs and GPU samples](literature_agent/hpml%20work/metrics/) |
| OP05 | [Latency and kernel tracing](https://github.com/jiatongliU7/FailureSensorIQ-Verification/blob/faa1c11bf945f146f01eac1a9af340acf2b1bc4e/workflow/BENCHMARK.md) | [Profiler records](https://github.com/jiatongliU7/FailureSensorIQ-Verification/tree/faa1c11bf945f146f01eac1a9af340acf2b1bc4e/workflow/l4_profile/results) |
| FFT | [CPU benchmark](simulation_optimization/README.md) | [Trials](simulation_optimization/results/runs.csv) |
| Retrieval | [Protocol](literature_agent/benchmarks/README.md) | [Baseline](literature_agent/benchmarks/baseline.json) · [Optimized](literature_agent/benchmarks/optimized.json) |
| Surrogate | [Evaluation protocol](surrogate/README.md) | [Held-out results](surrogate/runs/v111_round2/SUMMARY.md) |

### 6.4 Evaluation

After Section 6.1, run the commands from the repository root. Choose one of the three options below to check the same [OP05 claim](workflow/op05_unbalance_archive.json). At the pump-side bearing housing, does L1 rotor unbalance increase the Y-axis acceleration peak at shaft frequency?

All three options retrieve matched healthy and faulty cases through Pump MCP. They use archived readings at 25 °C. For new MATLAB simulations, see the [runbook](workflow/RUNBOOK.md).

#### Offline verification

```bash
./workflow/start.sh
```

This skips literature inference and checks the archived pair without a model, API key or GPU. The change falls below the detection threshold. The workflow reports `NOT_DETECTABLE` for the measurement and `INCONCLUSIVE` for the claim. Results go to `local_runs/archive_<id>/`.

#### Live local inference with Ollama

After installing [Ollama](https://ollama.com/download), run the local launcher from the repository root.

```bash
./workflow/auto.sh
```

The launcher starts Ollama and downloads Qwen3-4B if needed. Verify reads a [bundled paper excerpt](workflow/corpus/unbalance_excerpt.jsonl) with model response caching disabled. The judge combines the literature verdict with the result from the archived pair.

In our OP05 run, the excerpt described a change in vibration without specifying the Y-axis peak at OP05. The workflow completed with `INCONCLUSIVE`. Check `pipeline_status` for execution success and `final.verdict` for the decision.

#### Live inference with an OpenAI-compatible API

Use an existing Chat Completions endpoint that supports strict JSON schemas. The example assumes a [local vLLM server](workflow/serve_l4.sh) is already running. The [API configuration](workflow/literature.live.example.json) searches arXiv, OpenAlex and Semantic Scholar, so it needs network access and may return different evidence from the bundled excerpt.

```bash
(
  export LIT_MODEL_BASE_URL=http://127.0.0.1:8000/v1
  export LIT_MODEL=Qwen/Qwen2.5-7B-Instruct
  ./workflow/start.sh run --claim workflow/op05_unbalance_archive.json \
    --simulation mcp --literature live --review-policy model \
    --literature-config workflow/literature.live.example.json \
    --out "local_runs/api_$(date +%Y%m%d_%H%M%S)"
)
```

For a hosted provider, replace the URL and model ID above and set `LIT_MODEL_API_KEY` in your environment. Keep credentials out of the repository. The provider receives the claim and retrieved excerpts and may charge for inference.

#### Inspect a live run

Open the directory printed by the Ollama launcher (`local_runs/auto_<id>/`) or the API directory specified by `--out`. Both examples use model review without human validation.

| File | What to check |
|---|---|
| `literature.json` | Evidence, citations, model calls and cache hits |
| `literature-receipt.json` | Model backend, model ID and report origin |
| `healthy.json`, `fault.json` | Matched MCP responses |
| `judgment.json` | Sensor values, threshold and joint decision |
| `summary.json` | Stage timings, execution status and final verdict |

#### Standalone judge and regression tests

The following independent example uses saved **X-axis** readings and no literature report. It returns `INCONCLUSIVE` because the claim lacks a numeric threshold. See the [worked example](workflow/README.md).

```bash
python3 workflow/judge.py \
  --claim workflow/op05_unbalance.json \
  --healthy pump_simulator/examples/results/case_healthy_OP05.output.json \
  --fault pump_simulator/examples/results/case_unbalance_L1_OP05.output.json
```

Run the workflow tests separately.

```bash
.venv-workflow/bin/python -m unittest discover -s workflow/tests
```

### 6.5 Profiling

Rebuild the [OP05 figure](workflow/l4_profile/OP05-L4.png) from archived CUDA traces in a separate directory.

```bash
mkdir -p local_runs
profile_dir=$(mktemp -d local_runs/profile.XXXXXXXX)
cp -R workflow/l4_profile "$profile_dir/op05"
MPLBACKEND=Agg .venv-workflow/bin/python "$profile_dir/op05/analyze.py"
```

### 6.6 Quickstart: Headline Result

After Section 6.1, run this command from the repository root to recompute the headline speedup from archived records on CPU.

```bash
bash scripts/verify_results.sh
```

Expected output includes `Verified 80 pairs, 73 completed in both arms, 2.646x speedup.` The script also checks adaptive retrieval and rebuilds the L4 plots under `local_runs/`. Use `bash scripts/verify_results.sh --l4-only` to skip the Pump80 download and checks.

**Checkpoints:** None required for archived verification.

---

## 7. Experiment Tracking

- **Dashboard:** [Public W&B dashboard](https://forge.coreweave.com/wandb/joey0705-columbia-university/hpml-failuresensoriq/reports/FailureSensorIQ-HPML-results--VmlldzoxODQ1MDYzMw==)
- **Platform:** Weights & Biases
- **Run group:** `team-results-1218` · **Job type:** `benchmark-import`
- **Baseline:** [Serial control](https://forge.coreweave.com/wandb/joey0705-columbia-university/hpml-failuresensoriq/runs/team1218-control) (`team1218-control`)
- **Optimized:** [Optimized](https://forge.coreweave.com/wandb/joey0705-columbia-university/hpml-failuresensoriq/runs/team1218-optimized) (`team1218-optimized`)
- **Timing:** Use the [original Pump80 measurements](workflow/evaluations/2026-12-17-pump80-l4/) for inference time. W&B runtime for these imported runs measures the import itself.
- **Report or saved view:** [FailureSensorIQ HPML results](https://forge.coreweave.com/wandb/joey0705-columbia-university/hpml-failuresensoriq/reports/FailureSensorIQ-HPML-results--VmlldzoxODQ1MDYzMw==)

---

## 8. Correctness, Trade-offs and Observations

**Correctness or quality check:** For the **73 claims that completed in both runs**, the literature verdicts and joint verdicts agreed across runs. Six failed in both runs. PA053 failed only in serial. Each configuration ran once. The optimized service was warm, and the serial run resumed after claim 48. See the [paired records and timing protocol](workflow/evaluations/2026-12-17-pump80-l4/).

Across the four caching settings, 821 of 960 attempts completed and 139 failed validation. Of the 206 document-first pairs that completed in both settings, all agreed. For claim-first prompts, 7 of 193 completed pairs differed. The [experiment notes](literature_agent/hpml%20work/README.md) document run order, output lengths and the driver change.

**Observations**

- **Prefix caching:** [Slide 10](deliverables/Team38_HPML_Final_Presentation.pdf) reports a 70.3% reduction in first-token time. Generation still accounted for most of the work, and mean claim time fell 4.86%.
- **FFT:** [All 35,611,172 complex bins](simulation_optimization/README.md) matched with zero maximum error at relative and absolute tolerances of 1e-10.
- **Trade-offs:** [Interpolation](surrogate/runs/v111_round2/SUMMARY.md) reduced mean NRMSE from 0.2422 to 0.1517 but took 112.72 μs per prediction compared with 14.16 μs for the fastest network.
- **What did not work:** The [adaptive run](workflow/evaluations/2026-12-17-wide80/) used more papers and made 828 model calls. Errors rose from 6 to 16, and label matches fell from 34 to 26 across 80 attempts. Other settings changed too.

![Mean latency and throughput across the four L4 prompt and cache settings](literature_agent/hpml%20work/KV-cache-L4.png)

### How a claim is evaluated

1. **Literature** — Retrieve relevant passages and check each citation against the supplied document and sentence IDs.
2. **Simulation** — Match the fault, sensor and operating conditions. Compare the change from a healthy baseline with the registered detection threshold.
3. **Decision** — Keep the decisive result when the other source abstains. Return `INCONCLUSIVE` when the sources disagree or both abstain. Track execution errors separately.

See the [decision rules](workflow/JUDGMENT.md) for the evidence and conflict checks. The workflow queries archived sensor readings. The benchmark excludes fresh MATLAB simulation.

---

## 9. AI Use Disclosure
We used ChatGPT and Codex to clarify technical concepts, debug code, and improve the grammar and readability of our writing. We verified the suggested changes through testing and manual review.

## 10. License and Citation

The [MIT License](LICENSE) applies only to original code that Team 38 has the right to license. It excludes all data and third-party materials.

The [FailureSensorIQ dataset](https://huggingface.co/datasets/ibm-research/FailureSensorIQ) is distributed under Apache-2.0. Third-party materials retain their own terms.

```bibtex
@misc{team382026hpml,
  title  = {Verified FailureSensorIQ},
  author = {You, Pengyu and Zhang, Xuanyi and Gu, Tianhe and Chen, Shi and Liu, Jiatong},
  year   = {2026},
  note   = {HPML Fall 2026 Final Project, Columbia University},
  url    = {https://github.com/jiatongliU7/FailureSensorIQ-Verification}
}
```

**Contact:** [Open a GitHub issue](https://github.com/jiatongliU7/FailureSensorIQ-Verification/issues).
