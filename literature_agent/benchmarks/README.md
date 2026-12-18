# Literature Agent HPML benchmarks

The additional [fixed 80-relation strong-scaling experiment](STRONG_SCALING.md)
measures workers 1/2/4/8 on top of these optimizations. Its local dry-run and
synthetic I/O measurements have separate scopes from the results below.

[Baseline revision a3a560d](https://github.com/jiatongliU7/FailureSensorIQ-Verification/commit/a3a560d1794f6992e47098aa85604435a1b28d5f). Each version ran three times on Windows with Python 3.12.14. Each task started with a fresh temporary SQLite database and agent in every trial. Each trial runs a first pass and repeats the same inputs on the same agent. Results below are medians across trials. No external service, model inference or MATLAB solver ran in the pipeline benchmark.

| Task | Pass | Baseline → optimized (s) | Speedup | p95 request (ms) | Requests/s | Optimized search hits |
|---|---|---:|---:|---:|---:|---:|
| 12 SciFact verify requests | First | 5.121 → 0.393 | 13.03× | 441.95 → 36.93 | 2.34 → 30.54 | 0/12 |
| 12 SciFact verify requests | Repeat | 5.132 → 0.383 | 13.39× | 443.90 → 35.83 | 2.34 → 31.32 | 12/12 |
| 80 pump preparations | First | 9.651 → 2.247 | 4.30× | 129.61 → 32.74 | 8.29 → 35.60 | 221/240 |
| 80 pump preparations | Repeat | 9.628 → 2.323 | 4.15× | 125.75 → 33.74 | 8.31 → 34.44 | 240/240 |

**Startup matters.** Including initialization in each trial before taking the median, the first SciFact pass went from 5.238 s to 1.018 s (5.15×) and pump preparation from 9.678 s to 2.281 s (4.24×). Median SciFact initialization increased from 0.116 s to 0.620 s. A separate Python tracemalloc sample started after corpus loading measured about 17.6 MiB retained for the index (35,713 terms and 560,313 postings). One-off CLI calls can be slower. Reuse a single agent for multiple requests.

## What changed

- Read the local JSONL corpus once. Build compact document ID and double-precision BM25 posting arrays once per agent. Score matching postings and select top k with deterministic tie breaking. Keep candidate reranking on the candidate set. Pure local searches avoid thread pool startup.
- Cache local rankings by query and limit. JSON setting `local_cache_size` defaults to 256 entries, accepts 0–4096, and 0 disables the LRU. Results are copied before being returned. Recreate the agent after corpus changes and restart the process after bundled schema changes.
- Reuse a thread-local SQLite connection within each request or batch. Commit each run event with its state atomically. Read both in one snapshot. Keep WAL and durable event logging. Reuse parsed simulator schemas and protect mutable output fields.
- Share concurrent misses for the same remote search, PDF or cache-enabled model key within one agent. Failed calls are retryable. Existing TTLs and model budgets apply. A shared response counts as cached and incurs zero additional reported tokens. Search metrics expose `search_cache_hits` and `retrieval_seconds`.
- In the separate offline burst demo, eight concurrent identical requests to a simulated 250 ms model produced eight uncached calls before and one after in each of three trials. The stub assigns 100 input tokens per invocation. This measures duplicate suppression only. Real savings depend on overlap, cache configuration and service behavior.

## Interpretation and checks

The verify task uses the repository's 12 train pilot inputs against 5,183 SciFact abstracts. Both versions retrieved 7 of 8 gold document references. The prepare task uses the 8 × 10 fault/sensor grid from the requirement registry, fixed execution coordinates and the synthetic demo corpus. Both run with dry_run enabled. The first SciFact pass has zero query-cache hits, so exact-query reuse alone cannot explain the speedup. The small pump corpus emphasizes persistence and orchestration overhead. Repeated pump timings show some noise. There is no claim about scientific accuracy, live LLM latency, solver performance or the isolated speedup of any one change.

All 12 paired phase signatures matched. The comparison covers status, stopping reason, verdict, ordered queries, retrieved documents including scores, requirements and simulator handoff with generated run IDs removed. It excludes timing, traces and other volatile metadata. Wall time sums agent calls, including durable writes. CPU time also includes benchmark validation. p95 uses nearest rank, which is the maximum for the small SciFact sample. Hardware, filesystem and SQLite behavior affect the numbers.

## Reproduce

From the literature_agent directory, compare the checked-in measurements or run the optimized burst demo with Python 3.11+.

```sh
python benchmarks/compare.py benchmarks/baseline.json benchmarks/optimized.json
python benchmarks/bench_burst.py
```

For new runs, obtain [SciFact data](https://scifact.s3-us-west-2.amazonaws.com/release/latest/data.tar.gz) and extract data/corpus.jsonl. The harness checks its SHA-256 against the [pilot manifest](../experiments/scifact_pilot_2026-10-29/retrieval_only/manifest.json). Use a fresh output folder outside the repository. Example for Bash with Python 3.12 follows.

```sh
export PYTHONHASHSEED=0 PYTHONUTF8=1
out=$(mktemp -d)
git -C .. -c core.autocrlf=false archive a3a560d1794f6992e47098aa85604435a1b28d5f literature_agent | tar -x -C "$out"
python benchmarks/bench_burst.py --package "$out/literature_agent"
python benchmarks/bench_agent.py /path/to/data/corpus.jsonl "$out/before.json" --package "$out/literature_agent"
python benchmarks/bench_agent.py /path/to/data/corpus.jsonl "$out/after.json"
python benchmarks/compare.py "$out/before.json" "$out/after.json"
python -m unittest discover -s tests
```

For all integration tests install the optional PDF, MCP and jsonschema dependencies. On Windows use a fresh LF checkout (`git -c core.autocrlf=false clone ...`) or a Git archive for the byte-level simulator contract checks. The pilot output lock supports Windows and POSIX.
