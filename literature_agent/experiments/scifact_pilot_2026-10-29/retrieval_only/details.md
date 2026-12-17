# SciFact pilot, stage one

The first stage checked data ingestion and retrieval against real abstracts. Model classification accuracy, evidence interpretation and gains from additional rounds remained unmeasured.

## Setup

- Official SciFact training split, seed 20261023, four claims per class and 12 in total.
- Single-round BM25 retrieval over 5,183 abstracts with `top_k=5`.
- Selected claims shared no cited or evidence documents. All alternative evidence sets were preserved.
- No dev labels were used for tuning. Keep these development cases out of the final independent test set.

## Results

Retrieval recovered **7 of 8 annotated evidence documents (87.5%)**. The four insufficient-evidence cases had no annotated evidence documents and contributed nothing to the denominator. Mean retrieval time was 0.185 seconds per claim, excluding process startup, initial corpus loading and inference. Model calls, model tokens and model charges were all zero. Unmeasured accuracy remains undefined.

| Claim ID | Reference label | Found / annotated documents | Execution |
|---|---|---|---|
| 1348 | SUPPORTED | 1/1 | Retrieved without model inference |
| 1351 | REFUTED | 1/1 | Retrieved without model inference |
| 1391 | SUPPORTED | 1/1 | Retrieved without model inference |
| 858 | SUPPORTED | 1/1 | Retrieved without model inference |
| 890 | INCONCLUSIVE | 0/0 | Retrieved without model inference |
| 394 | SUPPORTED | 1/1 | Retrieved without model inference |
| 1246 | REFUTED | 0/1 | Retrieved without model inference |
| 287 | REFUTED | 1/1 | Retrieved without model inference |
| 1235 | INCONCLUSIVE | 0/0 | Retrieved without model inference |
| 400 | REFUTED | 1/1 | Retrieved without model inference |
| 174 | INCONCLUSIVE | 0/0 | Retrieved without model inference |
| 225 | INCONCLUSIVE | 0/0 | Retrieved without model inference |

For claim `1246`, document `7662395` ranked 21st under BM25, outside the top five. The recorded parameters and score remain unchanged.

## Planned comparison at this stage

Run direct, oracle, single and iterative inference. Oracle receives relevant abstracts or cited abstracts when evidence is insufficient, with labels and sentence IDs withheld. Report it separately as a diagnostic. Direct inference cannot detect absence from a fixed corpus, so also report accuracy on supported and refuted claims alone.

Local `data/` and `runs/` paths were Git-ignored and never pushed automatically. The [packaged results](../README.md) include the later model comparison.

[Official SciFact data](https://github.com/allenai/scifact)
