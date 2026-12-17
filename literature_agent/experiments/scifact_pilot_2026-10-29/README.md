# SciFact development pilot — experiment package

Packaged on 2026-10-29. This is a 12-claim **development pilot on SciFact train**, not a held-out benchmark result or an industrial-domain validation.

## Contents

- [Retrieval details](retrieval_only/details.md)
- [Retrieval details](retrieval_only/details.md)
- `retrieval_only/`: original 12-case retrieval smoke test, labels, manifest, summaries and individual reports in JSONL.
- `deepseek_four_modes/`: all 48 saved outcomes (12 cases × four methods), original summaries, session configuration, and the 31-row pre-resume backup.
- `error_cases.json`: all five non-success outcomes, retained rather than filtered out.
- `paired_comparison.json`: per-claim changes relative to the direct baseline; errors count as incorrect.
- `config.deepseek-pilot.json`: model and budget configuration, without credentials. For reproduction, use the canonical `examples/config.deepseek-pilot.json` so relative paths resolve correctly.
- `source_manifest.json`: hashes of the relevant implementation, tests and configuration at packaging time.
- `SHA256SUMS`: integrity hashes for this package's other files.

Full raw corpus, virtual environments, SQLite caches, lock files and credentials are excluded. Predictions retain prompts, quotations and model outputs needed to audit the recorded results; they are not a replacement for the source dataset.

## Dataset and setup

Official data: https://github.com/allenai/scifact

Archive: https://scifact.s3-us-west-2.amazonaws.com/release/latest/data.tar.gz

The sample manifest records input file hashes, seed 20261023 and claim IDs. The corpus contains 5,183 abstracts. The sample contains four supported, four refuted and four insufficient-evidence claims, with no shared cited/evidence documents among selected claims. Gold labels and rationale annotations were withheld from prediction prompts. Oracle document selection uses gold relevance deliberately as a diagnostic condition; this is not end-to-end retrieval.

The request model ID was `deepseek-flash`. Recorded API response model identifiers do not pin a unique model-weight snapshot. The earlier configuration discussion associated this service alias with DeepSeek-V4.1-Flash-1017; the artifacts themselves do not independently verify that exact snapshot.

Settings: JSON mode, reasoning effort low, max output tokens 8,192, top-k 5, at most 10 model-call attempts per claim for retrieval methods, and application model caching disabled. Provider-side prompt caching may still apply.

## Results

| Method | Correct / total | Accuracy (errors included) | Successful executions | Mean seconds / claim | Input tokens | Output tokens |
|---|---:|---:|---:|---:|---:|---:|
| direct | 6/12 | 50.0% | 11/12 | 3.97 | Unknown | Unknown |
| oracle | 8/12 | 66.7% | 12/12 | 5.43 | 12106 | 9148 |
| single | 6/12 | 50.0% | 12/12 | 27.50 | 83116 | 44047 |
| iterative | 6/12 | 50.0% | 8/12 | 28.98 | 96145 | 45262 |

- Retrieval-only smoke test: 7/8 annotated evidence documents retrieved (87.5% micro recall); no LLM judgement was performed in that run.
- Single and iterative model runs also retrieved 7/8 annotated evidence documents. Four insufficient-evidence cases have no positive gold documents and do not add to this denominator.
- The oracle condition improved by two correct answers over the direct baseline. This tiny development pilot does **not** establish statistical significance or generalization.
- Single and iterative retrieval did not improve aggregate accuracy over direct prompting in this run. Do not describe the result as a demonstrated retrieval accuracy gain.
- Direct has one recorded `ValueError`; its original exception message and model output were not preserved for that failed case, so its precise cause cannot be reconstructed.
- Iterative has three model-call-budget failures and one invalid sentence-reference failure. All remain in the accuracy denominator.
- Direct token totals are unknown because usage for one failure is missing. Monetary costs are unknown for all methods because price configuration was absent; unknown is not zero.
- Insufficient-evidence labels refer to the benchmark evidence scope. A direct model does not observe that corpus. The saved summary therefore also reports the support/refute subset accuracy.
- Reported elapsed time excludes setup/data loading; timings and provider behavior may change on rerun. This package is a result snapshot, not a claim of bit-for-bit repeatability.

## Reproduce

From the repository root:

```bash
cd literature_agent
python3.11 -m venv .venv
.venv/bin/python -m pip install -e '.[all]'
.venv/bin/python -m unittest discover -s tests -q
```

Download the official dataset and put `corpus.jsonl` and `claims_train.jsonl` under `data/scifact/`. Verify their SHA256 values against the packaged manifest. Set `LIT_MODEL_API_KEY` privately in the same shell; never put it in Git.

```bash
# Retrieval only; no model usage.
.venv/bin/python -m literature_agent.pilot --data-dir data/scifact --output runs/reproduction-retrieval

# All four model conditions; incurs API usage. Use a new output path.
.venv/bin/python -m literature_agent.pilot --data-dir data/scifact --config examples/config.deepseek-pilot.json --output runs/reproduction-model --run-models

# Resume an interrupted run without replacing saved outcomes, including errors.
.venv/bin/python -m literature_agent.pilot --data-dir data/scifact --config examples/config.deepseek-pilot.json --output runs/reproduction-model --run-models --resume
```

The original interrupted run was resumed from 31 saved outcomes. The pre-resume backup is included for audit; it must not be counted as 31 additional test results. Atomic persistence and directory locking were added for continuation. Source hashes describe the final code packaged here; early outcomes were generated before that persistence-only upgrade.

## Relationship to the agent workflow

See `../../workflow.md` for the English reporting note and flowchart. The pilot compares direct prediction, given-document judgement, single-round retrieval and multi-round retrieval. It does not run physical simulation or validate FailureSensorIQ industrial labels.
