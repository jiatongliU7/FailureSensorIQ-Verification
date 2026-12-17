# SciFact development pilot

`literature_agent.pilot` samples the official training split for development and keeps dev labels out of tuning. The corpus reader accepts both `doc_id` and `id`.

The default pilot selects 12 claims, four per class, with seed 20261023. The corpus contains 5,183 abstracts. Check retrieval first, then compare four inference methods.

## Data

Download `data.tar.gz` from [AllenAI's SciFact repository](https://github.com/allenai/scifact). Place `corpus.jsonl` and `claims_train.jsonl` in `data/scifact/`. Keep the data outside Git.

## Check retrieval without a model

Run from the Literature Agent project directory.

```bash
python -m literature_agent.pilot --data-dir data/scifact --output runs/scifact-pilot-new
```

Start with a fresh output directory. To continue an existing run, add `--resume`. The runner checks samples, data and model settings, then skips saved outcomes including errors. The first resume creates `predictions.before-resume.jsonl`. Writes use atomic replacement and the current runner prevents concurrent writers in one directory. A claim interrupted before saving may repeat calls. Recovery works at claim level. Older records without verifiable model provenance cannot resume.

## Run model verification

Configure `model_backend`, `model`, `model_base_url` and `model_key_env` before running.

```bash
python -m literature_agent.pilot \
  --data-dir data/scifact \
  --config /absolute/path/model-config.json \
  --output runs/scifact-pilot-model \
  --run-models
```

The four methods run in sequence.

- **Direct** asks the model to judge the claim without retrieval.
- **Oracle** supplies annotated relevant abstracts or cited abstracts for insufficient-evidence cases. It withholds labels and annotated sentence IDs.
- **Single** searches the fixed corpus once, extracts evidence and synthesizes a verdict.
- **Iterative** uses the same corpus and model budget with up to three retrieval rounds.

The pilot preserves alternative rationale sets and reports custom metrics separately from official SciFact scores. Without a configured model, `--run-models` raises an error. Retrieval-only accuracy stays null. Disabling application caching still allows provider caching.

Single and iterative each allow ten model attempts per claim by default. Direct and oracle each allow one. The full 12-claim run permits up to 264 attempts and typically uses fewer. Token usage depends on document and response lengths. Configure rates to estimate costs and keep unknown amounts distinct from zero.

## Outputs

- `manifest.json` records sample provenance, class counts, seed and input SHA-256 hashes.
- `cases.jsonl` contains reference labels and original alternative evidence sets for evaluation.
- `predictions.jsonl` stores each prediction, timing, tokens and raw model output as it completes.
- `summary.json` and `report.md` summarize each method.

The [initial retrieval check](../experiments/scifact_pilot_2026-10-29/retrieval_only/details.md) recovered 7 of 8 annotated documents (87.5% recall). The missing document ranked 21st under BM25. This stage ran without a model.

Reserve independent test claims. Direct inference cannot observe missing evidence in the fixed corpus, so also report accuracy on supported and refuted claims alone. Treat oracle as a diagnostic and report end-to-end retrieval separately.

## DeepSeek configuration

`examples/config.deepseek-pilot.json` requests `deepseek-flash`. The October 23, 2026 configuration notes associated this service alias with **DeepSeek-V4.1-Flash-1017**. The alias does not pin the model snapshot. Use the API ID in requests. The adapter preserves the response's `model` field when present for auditing.

[DeepSeek API reference](https://api-docs.deepseek.com/api/responses)

## Completed model pilot snapshot

The later 48-outcome model run has completed. See [the packaged experiment](../experiments/scifact_pilot_2026-10-29/README.md) for original predictions, error accounting and reproduction instructions. Earlier retrieval-only statements describe the initial smoke-test stage.
