# Verified FailureSensorIQ

COMS 6998 High Performance Machine Learning · Columbia University · Fall 2026 · Dr. Kaoutar El Maghraoui · Team Dhaval_2

**Which sensors can detect a pump fault?** The project evaluates 80 claims across eight faults and ten sensors. On an NVIDIA L4, prefix caching reduced mean time per claim by **4.86%** with document-first prompts. A separate benchmark measured a **2.65×** speedup for the combined workflow optimizations.

[Reproduce the results](#6-how-to-reproduce) · [Run one example](#quick-start) · [View the dashboard](https://forge.coreweave.com/wandb/joey0705-columbia-university/hpml-failuresensoriq/reports/FailureSensorIQ-HPML-results--VmlldzoxODQ1MDYzMw==) · [Download the records](https://github.com/jiatongliU7/FailureSensorIQ-Verification/releases/tag/pump80-data-v1)

## Team Information

### Contribution Statements

Slide 22 of the presentation summarizes the team roles below. Each member’s personal statement is still outstanding.

| Member | UNI | GitHub | Work and artifacts | Course steps |
|---|---|---|---|---|
| Pengyu You | py2304 | [YouPengyu](https://github.com/YouPengyu) | [Pump simulator](pump_simulator/), [MCP](pump_mcp/), GCP cases and [surrogates](surrogate/) | 01–02, 05–08 |
| Xuanyi Zhang | xz3588 | [JoyE-0705](https://github.com/JoyE-0705) | [Parallel FFT](simulation_optimization/), [BM25 retrieval](literature_agent/benchmarks/) and W&B | 01–08 |
| Tianhe Gu | tg3039 | [CsEgir](https://github.com/CsEgir) | [Literature agent](literature_agent/), citation checks and [L4 caching](literature_agent/hpml%20work/) | 01–08 |
| Shi Chen | cs4797 | [chen172225](https://github.com/chen172225) | [Prepare and worker scaling](literature_agent/benchmarks/) | 01–08 |
| Jiatong Liu | jl7751 | [jiatongliU7](https://github.com/jiatongliU7) | [Joint decisions](workflow/judge.py), [automation](workflow/auto.py) and [tests](workflow/tests/) | 01, 05, 07–08 |

## Submission Links

[GitHub repository](https://github.com/jiatongliU7/FailureSensorIQ-Verification) · [Public W&B report](https://forge.coreweave.com/wandb/joey0705-columbia-university/hpml-failuresensoriq/reports/FailureSensorIQ-HPML-results--VmlldzoxODQ1MDYzMw==) · [Presentation PDF](deliverables/TeamDhaval_2_HPML_Final_Presentation.pdf)

## 1. Problem Statement

Can a sensor detect a particular pump fault under specified operating conditions?
This project checks claims from [FailureSensorIQ](https://huggingface.co/datasets/ibm-research/FailureSensorIQ)
against published research and simulated pump readings. Each decision includes
the evidence used and the reason for the verdict.

The inference study measures the time spent processing shared papers and generating answers. The workflow benchmark also covers retrieval, storage and request scheduling.

## 2. Model and Setup

| Item | L4 prefix cache experiment |
|---|---|
| Model | Qwen2.5-7B-Instruct, BF16, one NVIDIA L4 |
| Server | Python 3.10, vLLM 0.31.0, PyTorch 2.13.0+cu132 |
| Workload | [80 pump claims](literature_agent/hpml%20work/pump80.jsonl), three passes per setting, four settings |
| Requests | Five extractions per claim with up to four in flight, then one synthesis |
| Controls | Claim-first or document-first prompts, each with caching off and on |

See the [server configuration and driver history](literature_agent/hpml%20work/README.md). The [two-paper workflow](workflow/PUMP80.md) and [adaptive retrieval](workflow/WIDE.md) use separate protocols.

### Pump archive and prediction task

The [case table](pump_mcp/data/sensor_responses.parquet) contains 381 records. The v1.10 plan covered 255 cases. Of these, 225 steady runs and 12 coast-downs finished. The 18 outer-race runs at 15 and 35 °C were cancelled. The [severity extension](surrogate/runs/v111_round2/detection_counts_25C.csv) added 126 completed steady cases at 25 °C for seven faults at L1 and L2. These cases support descriptive comparisons and training only.

The [surrogate](surrogate/README.md) predicts signed changes from a matched healthy case for seven sensor classes. Vibration uses acceleration in m/s². The 351 steady cases include 27 healthy references. MCP returns the archived case when available. Within the documented limits it can interpolate missing steady changes. Estimates contain no new detection verdict. [Input fields and units](pump_mcp/docs/INTERFACE.md) · [Operating points and severities](pump_simulator/protocol/V8-S1-v1.0/)

## 3. Baseline, Bottleneck and Optimizations

The [L4 trace](https://github.com/jiatongliU7/FailureSensorIQ-Verification/blob/faa1c11bf945f146f01eac1a9af340acf2b1bc4e/workflow/BENCHMARK.md) attributes 95.6% of GPU kernel time to decoding in one uncached 64-token run (slide 11). The cache study held the prompt order fixed within each comparison and measured both time to first token and total time per claim.

The [Pump80 benchmark](workflow/evaluations/2026-12-17-pump80-l4/) changed several settings together. Both runs used the same L4, Qwen2.5-7B-Instruct, document-first prompts, two fixed papers per claim and the same Pump MCP archive at L3 and 25 °C. All 80 retrieved text digests matched.

| Verify component | Serial control | Optimized |
|---|---|---|
| Literature retrieval | Recompute BM25 for each search | Precomputed postings and a local query cache |
| SQLite | New connection per operation | Reuse a connection within a request |
| Scheduling | One claim and one inference slot | Groups of four claims and four inference slots |
| vLLM prefix cache | Off | On, 33.04% of queried prefix tokens hit |
| Model response cache | Off | Enabled, zero hits |

Pump80 queried stored simulation features. Its timer excluded paper downloads, model startup, VM downtime and Prepare. Neither run processed raw vibration signals, trained a surrogate or launched MATLAB.

## 4. Results Summary

### Pump80 results

**The fixed two-paper workload took 58m 54s in serial and 22m 16s with the combined optimizations.** That is **2.65×** the throughput for 80 attempts, or **62.2% less active time**. This comparison measures the settings above together. It does not isolate any one contributor’s speedup.

| Same L4, 80 claims | Active time | LLM calls | Decisive | Inconclusive | Errors | Label matches |
|---|---:|---:|---:|---:|---:|---:|
| Serial | 3,534.05 s | 236 | 46 | 27 | 7 | 34/80 |
| Optimized | 1,335.84 s | 235 | 47 | 27 | 6 | 34/80 |

For the **73 claims that completed in both runs**, the literature verdicts and joint verdicts agreed across runs. Six failed in both runs. PA053 failed only in serial. Each configuration ran once. The optimized service was warm, and the serial run resumed after claim 48. See the [paired records and timing protocol](workflow/evaluations/2026-12-17-pump80-l4/).

### Component experiments in the presentation

Each row uses its own baseline. The slide numbers refer to the [team presentation](deliverables/TeamDhaval_2_HPML_Final_Presentation.pdf). The speedups cannot be multiplied.

| Slide | Experiment and workload | Baseline → comparison | Reported result and check |
|---|---|---|---|
| 7 | [FFT](simulation_optimization/README.md), 57 records | Serial NumPy → eight SciPy processes, longest files first | 19.39 → 5.21 s, **3.72×**. All 35,611,172 complex bins matched. |
| 8 | [Scheduling](simulation_optimization/results/runs.csv), eight processes | Static blocks → longest files first | 5.87 → 5.21 s, **11.1% less time**. Both use eight processes. |
| 9 | [BM25](literature_agent/benchmarks/README.md), 12 SciFact queries over 5,183 abstracts | Full scan → indexed search | 5.121 → 0.393 s, **13.03×** after setup and **5.15×** including startup. Zero first-pass query-cache hits. |
| 9 | [Offline Prepare](literature_agent/benchmarks/README.md), 80 synthetic pump inputs | Baseline → optimized after startup | 9.651 → 2.247 s, **4.30×**. No live inference. |
| 10–12 | [Verify](literature_agent/hpml%20work/README.md), L4, document first | Prefix cache off → on | First token 999.3 → 296.6 ms (**70.3% less**). Mean claim time 68.31 → 64.99 s (**4.86% less**). All 206 jointly completed pairs agreed. |
| 13 | [OP05](https://github.com/jiatongliU7/FailureSensorIQ-Verification/blob/faa1c11bf945f146f01eac1a9af340acf2b1bc4e/workflow/BENCHMARK.md), Apple M5, Qwen3-4B | Cache off → on for one repeated L1 claim | 15.955 → 14.443 s, **9.48% less time**. All eight verdicts were inconclusive. |
| 14 | [Surrogate](surrogate/runs/v111_round2/SUMMARY.md), 63 held-out L2 cases | Fastest network → interpolation | Mean NRMSE fell from 0.2422 to 0.1517. Latency rose from 14.16 to 112.72 μs per prediction. |
| 17 | Prepare, 16 relations on one H100 | One → eight workers, three trials per setting | Median 661.3 → 121.6 s, **5.44×**. Presentation only. See the evidence note below. |
| 20 | [Envelope extraction](simulation_optimization/README.md), two axes | Separate spectra → shared spectrum | **1.99×** median paired speedup. All six peaks matched. |

**Prepare evidence.** Slide 17 reports 576 model requests across 12 batches. The measurement covers attempts, regardless of whether the resulting inputs qualified for simulation. The underlying H100 trial logs are unavailable in this repository. The [published scaling records](literature_agent/benchmarks/STRONG_SCALING.md) cover local checks and simulated I/O. The [7.16× result](literature_agent/benchmarks/strong_scaling_results/summary.csv) uses simulated waits.

![Mean latency and throughput across the four L4 prompt and cache settings](literature_agent/hpml%20work/KV-cache-L4.png)

### Supplementary experiment: expanding literature coverage

**Why did the adaptive run take 74m 10s?** It processed the same 80 claims with a larger reading workload. Model call attempts rose from 235 to 828 (**3.52×**), and active time rose from 22m 16s to 74m 10s (**3.33×**). Indexed retrieval, four concurrent Verify workers, document-first prompts and prefix caching stayed enabled.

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

### Simulation decisions and surrogate checks

The [80 simulation decisions](pump_mcp/data/relation_results.csv) include 7 conditional supports, 46 cases of conditional counterevidence and 27 inconclusive results. The [decision guide](pump_mcp/data/RELATIONS_README.md) preserves both aggregation rules. The team revised the rule **after seeing the results** to align with the requirements. PA027 and PA070 changed. PA009 remains inconclusive because its environmental check is incomplete. An unmodeled path gives no evidence of irrelevance.

| Evaluation | Interpolation NRMSE | Original MLP NRMSE | Interpolation agreement | Always predict no detection |
|---|---:|---:|---:|---:|
| [Round 1, unseen operating points](surrogate/runs/v110_round1/SUMMARY.md) | 0.0814 | 0.1242 | 1,326/1,332 | 1,215/1,332 (91.22%) |
| [Round 2, unseen operating points](surrogate/runs/v111_round2/SUMMARY.md) | 0.0822 | 0.1167 | 2,172/2,178 | 2,040/2,178 (93.66%) |
| [Round 2, held-out L2](surrogate/runs/v111_round2/SUMMARY.md) | 0.1517 | 0.2422 | 423/423 | 411/423 (97.16%) |

Interpolation had lower macro NRMSE than every tested network. Both operating-point evaluations produced the same six PA070 false positives at L3, OP04 and OP06 at 15, 25 and 35 °C. Exclude near-resonant support cases and outer-race severity extrapolation. Agreement uses archived thresholds and numerical error bounds. Only 12 L2 comparisons were detectable.

[Timing protocol](surrogate/round2/config.json) · Apple M5 Pro CPU, batch one, 100 warm-ups and 1,000 timed calls per fold and seed. Interpolation used NumPy/SciPy float64. Networks used single-threaded PyTorch float32 with float64 transforms and five seeds. The recorded latencies exclude loading, encoding, MCP transport and decisions.

## 5. Repository Structure

| Component | Purpose |
|---|---|
| [Workflow](workflow/) | Run verification, inspect evidence and combine decisions |
| [Literature agent](literature_agent/) | Retrieve papers, validate quotations and prepare simulator inputs |
| [Pump MCP](pump_mcp/) | Query archived sensor measurements and relation verdicts |
| [Pump simulator](pump_simulator/) | Run the MATLAB model and inspect its assumptions |
| [Signal processing](simulation_optimization/) | Benchmark feature extraction and parallel scheduling |
| [Surrogate](surrogate/) | Explore learned approximations of the simulation |

## 6. How to Reproduce

### 6.1 Environment and headline reproduction

From the repository root, use Python 3.11 or 3.12 and Bash. This runs the existing
[L4 analysis](literature_agent/hpml%20work/README.md) on bundled measurements
and checks the [Pump80 release](workflow/evaluations/README.md) against its checksum.

```bash
python3 -m venv .venv-workflow
.venv-workflow/bin/python -m pip install -r requirements.txt
bash scripts/verify_results.sh
```

Use `bash scripts/verify_results.sh --l4-only` to skip the release download.
Generated figures stay under `local_runs/`. The checks reuse recorded outputs.
Fresh inference requires separate [fixed-candidate](workflow/PUMP80.md)
or [adaptive](workflow/WIDE.md) inputs and a running model server.

Expect a 2.646× throughput ratio for the fixed benchmark and 73 paired completions. The L4 output includes the two document-first means (68.31 and 64.99 seconds). This CPU check takes seconds to minutes after installation, depending on downloads and font caching. No model checkpoint is required.

### 6.2 Data and runtime requirements

The [recorded L4 runs](literature_agent/hpml%20work/metrics/), pump tables and [surrogate configurations](surrogate/) are included. The full check above downloads the Pump80 ZIP once per invocation unless a verified copy is present at `local_runs/pump80-evidence-v1.zip`. For an offline check after installation, use the L4-only option or supply the ZIP in advance.

Fresh physical cases require [MATLAB and simulator inputs](pump_simulator/README.md). Recreating cloud timings also requires comparable hardware and the original workloads. The private FFT input archive and raw simulation trajectories are not bundled. A fresh L4 inference experiment requires a model server and GPU. The tests below need neither cloud resources nor MATLAB.

### Quick start

Run the bundled healthy and unbalanced pump cases from the repository root
with Python 3.11 or later. This example needs no model, GPU or API key.

```bash
python3 workflow/judge.py \
  --claim workflow/op05_unbalance.json \
  --healthy pump_simulator/examples/results/case_healthy_OP05.output.json \
  --fault pump_simulator/examples/results/case_unbalance_L1_OP05.output.json
```

Expect **INCONCLUSIVE**. The vibration feature changes, but the example
lacks a numeric detection threshold. See the [worked example](workflow/README.md)
for the inputs required to reach a decision.

For fresh literature inference, install Ollama and run `./workflow/auto.sh`.
The launcher sets up a missing environment and downloads the model if needed. It uses a
bundled paper excerpt and archived simulation results. The [runbook](workflow/RUNBOOK.md)
also covers live search and new MATLAB runs.

### 6.3 Offline workflow tests

```bash
./workflow/setup.sh
.venv-workflow/bin/python -m unittest discover -s workflow/tests
```

### 6.4 Archive tests and minimal evaluation

Use the workflow environment above for the MCP and simulator tests. Use a separate Python 3.14 environment for evaluation because the archived PyArrow versions differ.

```bash
.venv-workflow/bin/python -m unittest discover -s pump_mcp/tests
.venv-workflow/bin/python -m unittest discover -s pump_simulator/tests
python3.14 -m venv surrogate/.venv
surrogate/.venv/bin/python -m pip install -r surrogate/requirements.txt
surrogate/.venv/bin/python -m unittest discover -s surrogate/tests
```

The last command checks the 80-row detection table and recomputes the primary interpolation result on 63 held-out L2 cases. It checks macro NRMSE of 0.1517 and agreement on 423 comparisons. It does not train networks, log runs or change the archive. Keep Python assertions enabled. See [full evaluation instructions](surrogate/README.md) for optional training.

### 6.5 Baseline, optimized runs and profiling

| Experiment | Measurements | Records |
|---|---|---|
| L4 prefix caching | [Configuration and four settings](literature_agent/hpml%20work/README.md) | [Attempt logs and GPU samples](literature_agent/hpml%20work/metrics/) |
| OP05 | [Latency and kernel tracing](https://github.com/jiatongliU7/FailureSensorIQ-Verification/blob/faa1c11bf945f146f01eac1a9af340acf2b1bc4e/workflow/BENCHMARK.md) | [Profiler records](https://github.com/jiatongliU7/FailureSensorIQ-Verification/tree/faa1c11bf945f146f01eac1a9af340acf2b1bc4e/workflow/l4_profile/results) |
| FFT | [CPU benchmark](simulation_optimization/README.md) | [Trials](simulation_optimization/results/runs.csv) |
| Retrieval | [Protocol](literature_agent/benchmarks/README.md) | [Baseline](literature_agent/benchmarks/baseline.json) · [Optimized](literature_agent/benchmarks/optimized.json) |
| Surrogate | [Evaluation protocol](surrogate/README.md) | [Held-out results](surrogate/runs/v111_round2/SUMMARY.md) |

### 6.6 Quickstart for the reported speedup

With the environment installed, run `bash scripts/verify_results.sh` from the repository root. The [single-case example](#quick-start) checks a separate decision path.

## 7. Experiment Tracking

The [public W&B report](https://forge.coreweave.com/wandb/joey0705-columbia-university/hpml-failuresensoriq/reports/FailureSensorIQ-HPML-results--VmlldzoxODQ1MDYzMw==) compares baseline and optimized runs. The [experiment guide](workflow/evaluations/) documents the release checksum, record layout and verification commands.

## 8. Correctness, Trade-offs and Observations

Across the four caching settings, 821 of 960 attempts completed and 139 failed validation. Of the 206 document-first pairs that completed in both settings, all agreed. For claim-first prompts, 7 of 193 completed pairs differed. The [experiment notes](literature_agent/hpml%20work/README.md) document run order, output lengths and the driver change.

**Counting outcomes.** The [12 attempt logs](literature_agent/hpml%20work/metrics/) contain 45 supported, 776 completed but inconclusive, zero refuted and 139 failed attempts. Count status before verdict because failed attempts also carry an inconclusive verdict.

**Physical scope.** The simulator uses illustrative parameters that have not been validated on an EBARA pump. It is not a digital twin. Only vibration was compared with public pump measurements. The separate V9-B comparison checked consistency after calibration and provides no independent validation. Conditional counterevidence applies only to the modeled conditions, L3 severity and specified instrument precision. End-to-end diagnostic accuracy on real equipment remains unverified.

### How a claim is evaluated

1. **Literature** — Retrieve relevant passages and check each citation against the supplied document and sentence IDs.
2. **Simulation** — Match the fault, sensor and operating conditions. Compare the change from a healthy baseline with the registered detection threshold.
3. **Decision** — Keep the decisive result when the other source abstains. Return `INCONCLUSIVE` when the sources disagree or both abstain. Track execution errors separately.

See the [decision rules](workflow/JUDGMENT.md) for the evidence and conflict checks. The workflow queries archived sensor readings. The benchmark excludes fresh MATLAB simulation.

## 9. AI Use Disclosure

**Yes. Known assistance so far.** Each member still needs to verify the scope of use and the checks performed before submission. The final disclosure must also appear in the report appendix.

| Tool | Use | Material affected | Checks and outstanding review |
|---|---|---|---|
| ChatGPT / Codex | Development and debugging assistance, code review, result checks and documentation edits | Pump simulator, MCP, surrogate pipeline, tests and this README | Offline tests and interpolation checks against archived data. No fresh MATLAB validation in the final review. |
| ChatGPT / Codex | Help drafting and revising presentation material and preparing the demonstration | Presentation and demo materials | Compared selected slide figures with the archived tables. Authors still need to review the text, interpretation and full disclosure. |

## 10. License and Citation

The [FailureSensorIQ dataset](https://huggingface.co/datasets/ibm-research/FailureSensorIQ) is distributed under Apache-2.0. Third-party materials retain their own terms. The team has not granted a repository-wide license.

**Suggested citation**

Pengyu You, Xuanyi Zhang, Tianhe Gu, Shi Chen and Jiatong Liu. *Verified FailureSensorIQ*. Columbia University, COMS 6998, Fall 2026. [Source and version history](https://github.com/jiatongliU7/FailureSensorIQ-Verification).

```bibtex
@misc{verifiedfailuresensoriq2026,
  author = {You, Pengyu and Zhang, Xuanyi and Gu, Tianhe and Chen, Shi and Liu, Jiatong},
  title = {Verified FailureSensorIQ},
  year = {2026},
  url = {https://github.com/jiatongliU7/FailureSensorIQ-Verification}
}
```

For questions, [open an issue](https://github.com/jiatongliU7/FailureSensorIQ-Verification/issues).
