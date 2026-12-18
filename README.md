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

## 3. Baseline, Bottleneck and Optimizations

In the document-first baseline, the first token arrived after 999.3 ms on average. With prefix caching it arrived after 296.6 ms. The [L4 profiling study](https://github.com/jiatongliU7/FailureSensorIQ-Verification/blob/faa1c11bf945f146f01eac1a9af340acf2b1bc4e/workflow/BENCHMARK.md) reports that decoding accounted for 95.6% of GPU kernel time in the uncached 64-token trace.

The [Pump80 control](workflow/evaluations/2026-12-17-pump80-l4/) processed claims serially. The optimized run combined indexed retrieval, connection reuse, four concurrent inference slots and prefix caching.

## 4. Results Summary

| Comparison | Baseline | Optimized | Measurement |
|---|---:|---:|---|
| Document-first, cache off vs. on | 68.31 s | 64.99 s | Mean wall time per claim attempt |
| Pump80, serial vs. combined optimizations | 3,534.05 s | 1,335.84 s | Active wall time for 80 claims |

![Mean latency and throughput across the four L4 prompt and cache settings](literature_agent/hpml%20work/KV-cache-L4.png)

### Pump80 results

On one NVIDIA L4, the optimized workflow took **22m 16s** versus **58m 54s**
for the serial control. All 73 claims completed by both runs received the
same verdict. The [paired benchmark](workflow/evaluations/2026-12-17-pump80-l4/)
measures the combined effect of the optimizations.

[Adaptive retrieval](workflow/evaluations/2026-12-17-wide80/) found article
body passages for all 80 claims. It took 74m 10s and encountered 16 errors.
A [targeted rerun](workflow/evaluations/2026-12-17-wide80/retry16/) recovered
all 16. The combined results contain 50 decisive answers, 34 of which
match the dataset labels.

These experiments use archived simulations. A simulated detection under
specific conditions does not establish performance on a physical pump.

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

Qwen models provided inference for the experiments. The table lists assistance with the project itself.

| Tool | Assistance | Affected material | Checks |
|---|---|---|---|
| ChatGPT / Codex | Workflow implementation and debugging, retrieval changes, experiment execution, interpretation of results, presentation and documentation support | Workflow code, Pump80 experiments, README, demo and presentation materials | Unit tests, paired record checks and comparison with saved logs |
| Cursor Agent | Earlier project overview | Root README history | [Recorded revision](https://github.com/jiatongliU7/FailureSensorIQ-Verification/commit/4639d8a) |

This record covers the assistance identified so far. Individual contributors have yet to confirm completeness and provide their conversation references.

## 10. License and Citation

The [FailureSensorIQ dataset](https://huggingface.co/datasets/ibm-research/FailureSensorIQ) is distributed under Apache-2.0. Third-party materials retain their own terms. The team has not granted a repository-wide license.

**Suggested citation**

Pengyu You, Xuanyi Zhang, Tianhe Gu, Shi Chen and Jiatong Liu. *Verified FailureSensorIQ*. Columbia University, COMS 6998, Fall 2026. [Source and version history](https://github.com/jiatongliU7/FailureSensorIQ-Verification).

For questions, [open an issue](https://github.com/jiatongliU7/FailureSensorIQ-Verification/issues).
