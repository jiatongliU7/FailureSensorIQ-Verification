# FailureSensorIQ Verification

Can a vibration sensor detect rotor unbalance at a given pump speed and load? This project checks claims like this against published evidence and paired simulations of a healthy and a faulty centrifugal pump. Each decision records the evidence, operating conditions and uncertainty that led to it.

[Run the workflow](workflow/RUNBOOK.md) · [Decision rules](workflow/JUDGMENT.md) · [Literature agent](literature_agent/README.md) · [Pump simulator](pump_simulator/README.md) · [Archived cases](pump_mcp/README.md)

## Try a saved case

Run the following from the repository root with Python 3.11 or later. The example uses the standard library and two saved responses. It works offline without MATLAB, model weights or API keys.

```sh
python3 workflow/judge.py \
  --claim workflow/op05_unbalance.json \
  --healthy pump_simulator/examples/results/case_healthy_OP05.output.json \
  --fault pump_simulator/examples/results/case_unbalance_L1_OP05.output.json
```

**Expected result — `INCONCLUSIVE`.** At operating point OP05, mild unbalance increases the selected acceleration feature by about 0.00786 m/s². The claim lacks a numerical detection threshold, and the feature has yet to be validated on a physical pump. A positive change alone cannot establish detectability. Add `--output report.json` to save the decision.

## Choose a workflow

| Goal | Entry point | What happens |
|---|---|---|
| Check an archived pair | [Setup and launch](workflow/RUNBOOK.md) | Run `./workflow/setup.sh` once, then `./workflow/start.sh`. The judge uses exact archive records and skips literature retrieval. |
| Include a local model | [Automatic workflow](workflow/auto.sh) | Run `./workflow/auto.sh` with Ollama installed. The first run downloads dependencies and model weights. The model reviews a limited paper excerpt. |
| Investigate a claim | [Literature agent](literature_agent/README.md) | Search a corpus, inspect source sentences and export a schema 3.0 case request. |
| Generate new waveforms | [MATLAB simulator](pump_simulator/README.md) | Run matched cases with a registered fault, severity, operating point and environment. |
| Query existing measurements | [Pump MCP service](pump_mcp/README.md) | Look up sensor features and relation verdicts. Supported off-grid estimates are labeled as interpolations and excluded from the exact-pair judge. |

## How the decision works

1. **Review the literature.** The agent reconstructs quotations from source sentences. Reviewers check whether each passage covers the specified fault, sensor and conditions.
2. **Compare matched cases.** The judge computes the signed change in a sensor feature and checks its numerical error against a prespecified threshold. Unavailable readings stay missing.
3. **Combine the evidence.** The [judge](workflow/README.md) reports `SUPPORTED`, `REFUTED` or `INCONCLUSIVE` and identifies which branch contributed. Conflicting evidence remains visible. If a paper also supplied simulation parameters, record that dependency when interpreting agreement.

## Data and experiments

The project builds on [IBM FailureSensorIQ](https://github.com/IBM/FailureSensorIQ). The pump mapping covers **8 faults × 10 sensor classes**. The [archive](pump_mcp/data/RELATIONS_README.md) contains 381 cases, including 351 completed steady cases, 12 coast-down cases and 18 cancellations. The reference pump uses illustrative parameters. These records support model comparisons and cannot establish field performance.

| Study | What was measured |
|---|---|
| [SciFact pilot](literature_agent/experiments/scifact_pilot_2026-10-29/README.md) | Four methods on 12 training claims. Retrieval found 7 of 8 annotated documents. This is a development sample. |
| [Literature retrieval](literature_agent/benchmarks/README.md) | Local indexing, caching, concurrent requests and run logging. |
| [Signal processing](simulation_optimization/results/REPORT.md) | Median batch time fell from 19.39 s to 5.21 s across 57 simulated cases. These timings exclude the MATLAB solver. |
| [Surrogate evaluation](surrogate/README.md) | Comparison of interpolation and neural networks on held-out operating points and severity levels. |

## Reproduce the checks

After running `./workflow/setup.sh`, run the offline integration tests from the repository root.

```sh
.venv-workflow/bin/python -B -m unittest discover -s workflow/tests -v
.venv-workflow/bin/python -B -m unittest discover -s pump_mcp/tests -v
```

See each module for its environment and test commands. Keep API keys, downloaded papers and generated runs outside version control.

## Attribution and reuse

See the [FailureSensorIQ dataset card](https://huggingface.co/datasets/ibm-research/FailureSensorIQ) and [SciFact](https://github.com/allenai/scifact) for upstream data and citation guidance. This repository has no project-wide license. Check the applicable terms before redistributing code, papers or manufacturer materials.
