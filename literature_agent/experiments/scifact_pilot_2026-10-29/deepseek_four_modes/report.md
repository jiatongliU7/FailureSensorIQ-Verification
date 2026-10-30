# SciFact development pilot

Actual model inference: True
Samples: 12; corpus: 5183 abstracts

| Mode | N | Accuracy | Retrieval recall | Mean seconds |
|---|---:|---:|---:|---:|
| direct | 12 | 0.5 | None | 3.974 |
| iterative | 12 | 0.5 | 0.875 | 28.979 |
| oracle | 12 | 0.6666666666666666 | None | 5.434 |
| single | 12 | 0.5 | 0.875 | 27.504 |

## Limits
- No actual model accuracy is reported for retrieval-only mode.
- Direct baseline cannot know absence of evidence in the fixed corpus; also compare SUPPORT/REFUTE subset.
- Oracle is diagnostic, not end-to-end retrieval performance.
- Pilot development samples must not be reused as held-out test claims.
- Cold application model cache; upstream provider prompt caching may still apply.
- Alternative rationales preserved; sentence-union metrics are not official SciFact scores.
