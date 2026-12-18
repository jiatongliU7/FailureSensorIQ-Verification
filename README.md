# FailureSensorIQ Verification

Can a sensor detect a particular pump fault under specified operating conditions?
This project checks claims from [FailureSensorIQ](https://github.com/IBM/FailureSensorIQ)
against published research and simulated pump readings. Each decision includes
the evidence used and the reason for the verdict.

[Quick start](#quick-start) · [Decision rules](workflow/JUDGMENT.md) · [Experiments](workflow/evaluations/) · [Download results](https://github.com/jiatongliU7/FailureSensorIQ-Verification/releases/tag/pump80-data-v1)

## Quick start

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
The first run installs dependencies and downloads model weights. It uses a
bundled paper excerpt and archived simulation results. The [runbook](workflow/RUNBOOK.md)
also covers live search and new MATLAB runs.

## How a claim is evaluated

1. **Literature** — Retrieve relevant passages and check each citation against the supplied document and sentence IDs.
2. **Simulation** — Match the fault, sensor and operating conditions. Compare the change from a healthy baseline with the registered detection threshold.
3. **Decision** — Keep the decisive result when the other source abstains. Return `INCONCLUSIVE` when the sources disagree or both abstain. Track execution errors separately.

## Pump80 results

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

## Components

| Component | Purpose |
|---|---|
| [Workflow](workflow/) | Run verification, inspect evidence and combine decisions |
| [Literature agent](literature_agent/) | Retrieve papers, validate quotations and prepare simulator inputs |
| [Pump MCP](pump_mcp/) | Query archived sensor measurements and relation verdicts |
| [Pump simulator](pump_simulator/) | Run the MATLAB model and inspect its assumptions |
| [Signal processing](simulation_optimization/) | Benchmark feature extraction and parallel scheduling |
| [Surrogate](surrogate/) | Explore learned approximations of the simulation |

## Tests

```bash
./workflow/setup.sh
.venv-workflow/bin/python -m unittest discover -s workflow/tests
```

The [experiment guide](workflow/evaluations/) explains how to verify published
metrics without a GPU. The [original dataset](https://huggingface.co/datasets/ibm-research/FailureSensorIQ)
and upstream tools retain their respective licenses.
