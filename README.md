# Verified FailureSensorIQ

COMS 6998 High Performance Machine Learning · Columbia University · Fall 2026 · Dr. Kaoutar El Maghraoui · Team Dhaval_2

**Which sensors can detect a pump fault?** The project evaluates 80 claims across eight faults and ten sensors. On an NVIDIA L4, prefix caching reduced mean time per claim by **4.86%** with document-first prompts. A separate benchmark measured a **2.65×** speedup for the combined workflow optimizations.

**[Presentation slides (PDF, 23 pages)](deliverables/TeamDhaval_2_HPML_Final_Presentation.pdf)** · [Reproduce the results](#6-how-to-reproduce) · [Run one example](#quick-start) · [View the dashboard](https://forge.coreweave.com/wandb/joey0705-columbia-university/hpml-failuresensoriq/reports/FailureSensorIQ-HPML-results--VmlldzoxODQ1MDYzMw==) · [Download the records](https://github.com/jiatongliU7/FailureSensorIQ-Verification/releases/tag/pump80-data-v1)

## Team Information

### Team contributions

The [presentation](deliverables/TeamDhaval_2_HPML_Final_Presentation.pdf) defines the workflow steps on slide 2 and summarizes team roles on slide 22. The links below trace each role to project files and selected commits.

| Member | UNI | GitHub | Technical work and artifacts | Workflow steps | Selected commits |
|---|---|---|---|---|---|
| Pengyu You | py2304 | [YouPengyu](https://github.com/YouPengyu) | [MATLAB pump simulator](pump_simulator/src/), GCP cases, [MCP service](pump_mcp/server.py) and [surrogate evaluation](surrogate/round2/experiment.py) | 01–02, 05–08 | [`6ca9d12`](https://github.com/jiatongliU7/FailureSensorIQ-Verification/commit/6ca9d12008c58dfb248dab488472c21f1b0f136c) [`945a480`](https://github.com/jiatongliU7/FailureSensorIQ-Verification/commit/945a480f551b4fa2399406f85beb48a5707997ea) [`0c10ab9`](https://github.com/jiatongliU7/FailureSensorIQ-Verification/commit/0c10ab9c71e3707ef7cc08d29808347676fa9349) |
| Xuanyi Zhang | xz3588 | [JoyE-0705](https://github.com/JoyE-0705) | [Parallel FFT and workload scheduling](simulation_optimization/benchmark.py), [BM25 indexing](literature_agent/literature_agent/index.py) and W&B dashboard | 01–08 | [`d51d310`](https://github.com/jiatongliU7/FailureSensorIQ-Verification/commit/d51d3100d866c69e066411b20da062cfe7bccb1e) [`6738951`](https://github.com/jiatongliU7/FailureSensorIQ-Verification/commit/67389514fd43fbaac9e899db1da1cb7f5e969dc0) |
| Tianhe Gu | tg3039 | [CsEgir](https://github.com/CsEgir) | [Literature verification and citation checks](literature_agent/literature_agent/), [L4 prefix caching](literature_agent/hpml%20work/analyze_l4.py) and [GPU profiling](workflow/BENCHMARK.md) | 01–08 | [`5ac3318`](https://github.com/jiatongliU7/FailureSensorIQ-Verification/commit/5ac33186205c50e1c3ca8a84a626694a85dd3734) [`a1d2bfe`](https://github.com/jiatongliU7/FailureSensorIQ-Verification/commit/a1d2bfecc52c4831d803397b90e15d8685d43d4a) [`faa1c11`](https://github.com/jiatongliU7/FailureSensorIQ-Verification/commit/faa1c11bf945f146f01eac1a9af340acf2b1bc4e) |
| Shi Chen | cs4797 | [chen172225](https://github.com/chen172225) | [Simulator input preparation and parameter extraction](literature_agent/literature_agent/preparation.py), [batch parallelism and strong scaling](literature_agent/benchmarks/strong_scaling.py) | 01–08 | [`ec1dc36`](https://github.com/jiatongliU7/FailureSensorIQ-Verification/commit/ec1dc364d1b3c3a5f1aaac8ba4d047d7299e8f1e) [`1b714a4`](https://github.com/jiatongliU7/FailureSensorIQ-Verification/commit/1b714a4c527cf12ccb5085676f40037965b71fa0) |
| Jiatong Liu | jl7751 | [jiatongliU7](https://github.com/jiatongliU7) | [Joint verification](workflow/judge.py), [workflow automation](workflow/auto.py) and [end-to-end Pump80 evaluation](workflow/evaluations/2026-12-17-pump80-l4/) | 01, 05, 07–08 | [`8037b6f`](https://github.com/jiatongliU7/FailureSensorIQ-Verification/commit/8037b6f114e9982166462ceba0a235a8b72fccf5) [`b1eadf1`](https://github.com/jiatongliU7/FailureSensorIQ-Verification/commit/b1eadf175ee46813037f7712e21148478aa949c9) [`1668814`](https://github.com/jiatongliU7/FailureSensorIQ-Verification/commit/16688149748ce10d6ca2304f41a2cc26373c66af) |

### Contribution Statements

Individual statements from the five team members are pending.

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

### Rebuild the L4 figure and verify the Pump80 tables

From the repository root, use Python 3.11 and Bash. This runs the existing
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

### Tests

```bash
./workflow/setup.sh
.venv-workflow/bin/python -m unittest discover -s workflow/tests
```

### Baseline, optimized runs and profiling

| Experiment | Measurements | Records |
|---|---|---|
| L4 prefix caching | [Configuration and four settings](literature_agent/hpml%20work/README.md) | [Attempt logs and GPU samples](literature_agent/hpml%20work/metrics/) |
| OP05 | [Latency and kernel tracing](https://github.com/jiatongliU7/FailureSensorIQ-Verification/blob/faa1c11bf945f146f01eac1a9af340acf2b1bc4e/workflow/BENCHMARK.md) | [Profiler records](https://github.com/jiatongliU7/FailureSensorIQ-Verification/tree/faa1c11bf945f146f01eac1a9af340acf2b1bc4e/workflow/l4_profile/results) |
| FFT | [CPU benchmark](simulation_optimization/README.md) | [Trials](simulation_optimization/results/runs.csv) |
| Retrieval | [Protocol](literature_agent/benchmarks/README.md) | [Baseline](literature_agent/benchmarks/baseline.json) · [Optimized](literature_agent/benchmarks/optimized.json) |
| Surrogate | [Evaluation protocol](surrogate/README.md) | [Held-out results](surrogate/runs/v111_round2/SUMMARY.md) |

## 7. Experiment Tracking

The [public W&B report](https://forge.coreweave.com/wandb/joey0705-columbia-university/hpml-failuresensoriq/reports/FailureSensorIQ-HPML-results--VmlldzoxODQ1MDYzMw==) compares baseline and optimized runs. The [experiment guide](workflow/evaluations/) documents the release checksum, record layout and verification commands.

## 8. Correctness, Trade-offs and Observations

Across the four caching settings, 821 of 960 attempts completed and 139 failed validation. Of the 206 document-first pairs that completed in both settings, all agreed. For claim-first prompts, 7 of 193 completed pairs differed. The [experiment notes](literature_agent/hpml%20work/README.md) document run order, output lengths and the driver change.

### How a claim is evaluated

1. **Literature** — Retrieve relevant passages and check each citation against the supplied document and sentence IDs.
2. **Simulation** — Match the fault, sensor and operating conditions. Compare the change from a healthy baseline with the registered detection threshold.
3. **Decision** — Keep the decisive result when the other source abstains. Return `INCONCLUSIVE` when the sources disagree or both abstain. Track execution errors separately.

See the [decision rules](workflow/JUDGMENT.md) for the evidence and conflict checks. The workflow queries archived sensor readings. The benchmark excludes fresh MATLAB simulation.

## 9. AI Use Disclosure

## 10. License and Citation

The [FailureSensorIQ dataset](https://huggingface.co/datasets/ibm-research/FailureSensorIQ) is distributed under Apache-2.0. Third-party materials retain their own terms. The team has not granted a repository-wide license.

**Suggested citation**

Pengyu You, Xuanyi Zhang, Tianhe Gu, Shi Chen and Jiatong Liu. *Verified FailureSensorIQ*. Columbia University, COMS 6998, Fall 2026. [Source and version history](https://github.com/jiatongliU7/FailureSensorIQ-Verification).

For questions, [open an issue](https://github.com/jiatongliU7/FailureSensorIQ-Verification/issues).
