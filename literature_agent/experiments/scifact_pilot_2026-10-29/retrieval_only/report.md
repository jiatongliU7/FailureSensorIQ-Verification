# SciFact development pilot

Actual model inference: False
Samples: 12; corpus: 5183 abstracts

| Mode | N | Accuracy | Retrieval recall | Mean seconds |
|---|---:|---:|---:|---:|
| single | 12 | NOT RUN | 0.875 | 0.185 |

## Limits
- No actual model accuracy is reported for retrieval-only mode.
- Direct baseline cannot know absence of evidence in the fixed corpus; also compare SUPPORT/REFUTE subset.
- Oracle is diagnostic, not end-to-end retrieval performance.
- Pilot development samples must not be reused as held-out test claims.
- Cold application model cache; upstream provider prompt caching may still apply.
- Alternative rationales preserved; sentence-union metrics are not official SciFact scores.
