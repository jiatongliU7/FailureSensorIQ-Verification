# SciFact development pilot

The pilot samples the official training split and keeps development labels out of tuning. Corpus records accept either doc_id or id.

The default seed (20261023) selects four claims per class from a corpus of 5,183 abstracts. Check retrieval first, then run the four model conditions.

## Data

Download data.tar.gz from [SciFact](https://github.com/allenai/scifact). Place corpus.jsonl and claims_train.jsonl under `data/scifact/` in the agent directory. Keep the dataset out of Git.

## Retrieval check

Run from the literature agent directory.

```bash
python -m literature_agent.pilot --data-dir data/scifact --output runs/scifact-pilot-new
```

Use a fresh directory or add `--resume`. The pilot checks sample, dataset and model provenance before skipping saved records, including errors. The first resume creates predictions.before-resume.jsonl. Writes are atomic. Use one writer per directory. An interrupted claim may require repeated calls. Older records without verifiable provenance cannot resume.

## Model evaluation

Configure model_backend, model, model_base_url and model_key_env first.

```bash
python -m literature_agent.pilot \
  --data-dir data/scifact \
  --config /absolute/path/model-config.json \
  --output runs/scifact-pilot-model \
  --run-models
```

The conditions run in this order.

- **Direct** asks the model to judge the claim without retrieval.
- **Oracle** supplies relevant abstracts or cited abstracts for cases without evidence. Labels and rationale indices stay hidden.
- **Single** retrieves, extracts and synthesizes once over the full corpus.
- **Iterative** uses the same corpus and model budget for up to three rounds.

The pilot retains alternative rationales and uses its own summary metrics. Retrieval-only accuracy stays null. Model runs require a configured backend. Provider caching may still apply when the application cache is disabled.

Direct and oracle each allow one attempt per claim. Single and iterative each allow ten. The upper bound is 264 attempts for 12 claims. Costs depend on token counts and configured prices.

## Output

- `manifest.json` records the split, class counts, seed and input hashes.
- `cases.jsonl` contains labels and alternative evidence sets.
- `predictions.jsonl` stores each prediction, latency, token counts and raw responses.
- `summary.json` and `report.md` summarize each method.

The retrieval smoke test found 7 of 8 annotated documents (87.5% recall). The missing document ranked 21st under BM25. This stage used no model.

Reserve separate test cases for independent evaluation. Report direct accuracy on supported and refuted claims separately because the model cannot know which documents the corpus lacks. Oracle access serves as a diagnostic.

## DeepSeek configuration

The [pilot configuration](../examples/config.deepseek-pilot.json) requested the service alias `deepseek-flash`. The adapter records the returned model identifier when available. An alias cannot establish a unique weight snapshot.

See the [provider response documentation](https://api-docs.deepseek.com/api/responses).

## Completed model pilot snapshot

The later 48-outcome model run has completed. See [the packaged experiment](../experiments/scifact_pilot_2026-10-29/README.md) for original predictions, error accounting and reproduction instructions. Earlier retrieval-only statements describe the initial smoke-test stage.
