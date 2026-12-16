# Independent-relation strong scaling

This experiment applies the course's strong-scaling method: hold the same 80
pump fault–sensor relations fixed and vary only independent-run workers over
1, 2, 4 and 8. It extends `6738951` and retains main's case 3.0 handoff. It uses
CPU task parallelism, without DDP gradient collectives or new CUDA kernels.
Each relation uses the original retrieval, follow-up, prompts, evidence checks,
budgets and stopping conditions.

## Run

From `literature_agent/`, with Python 3.11+ and no external data or model key:

```sh
PYTHONHASHSEED=0 python -B benchmarks/strong_scaling.py --out /path/to/new-results --trials 3
```

The benchmark and core use only the standard library. Optional MCP, PDF and
jsonschema packages are needed for all integration/contract tests. The output
directory must be new. Outputs are `runs.json`, `summary.csv` and `SUMMARY.md`.
Every worker count/trial uses a fresh agent/database; worker order rotates by
trial. Setup is measured separately and excluded from batch wall time.

`S(p) = median(T(1)) / median(T(p))`; efficiency is `E(p) = S(p) / p`.
CPU time, throughput and nearest-rank p95 are retained. Service latency measures
the whole call inside a worker; completion latency starts at batch submission
and includes input validation, queueing and service. Global actual model/search
call limits remain 8 at every worker count. All cases use the same explicit
severity/OP/variant/environment/scenario selection.

## Separate workloads

- **local_dry_run:** the existing synthetic demo corpus, no model or inserted
  waiting. It measures orchestration, lookup and durable I/O. The GIL, SQLite
  write contention and scheduling overhead can make more workers slower. Default
  `batch_workers=1` stays unchanged.
- **scripted_io:** a fully artificial provider and extractor with configurable
  10 ms search and 50 ms model waits by default. The extractor copies explicit
  fixture values and units into the normal schema. Real quotation, number/unit,
  conflict and handoff checks execute. Model caching is disabled; every batch
  makes 80 physical fixture-model calls. The source is synthetic, the evidence
  profile stays draft and ready stays false. This demonstrates overlap of
  independent waits, not measured online LLM speedup or extraction accuracy.

The script refuses to summarize if input order, status, stopping reason, queries,
per-case budgets, prompts/raw outputs, source documents, requirements, parameter
candidates, evidence or simulator handoff change across workers/trials. Semantic
signatures omit generated run IDs, timing, cache-hit diagnostics and traces.
Source SHA-256, Python/platform and case-level timings/signatures are recorded.
Compare runs on the same hardware and workload.

Measured results are in [`strong_scaling_results/`](strong_scaling_results/).
To regenerate their figure, install the optional `.[benchmark]` extra and run
`python benchmarks/plot_strong_scaling.py /path/to/results`; this writes PNG/PDF.
Existing BM25/cache results in [README.md](README.md) describe a different
experiment; their speedups must not be multiplied by these scaling ratios.

## Scheduling and failure behavior

The whole input and shared execution selection are validated before work. The
dynamic queue creates at most `batch_workers` threads and one executor future
per worker. Each worker reuses a thread-local SQLite connection, while every
durable operation keeps its own commit. Results retain input order and every
run keeps its own ID, trace and budgets.

Agent-wide search/PDF and actual model-call semaphores also cover direct calls
and simultaneous batches. Cache/coalescing waiters take no provider/model slot.
These are concurrency limits, not requests-per-minute quotas. Separate agents
or processes have separate limits. Injected custom models/providers must support
concurrent calls when concurrency is enabled.

Normal `unsupported`/`partial_error` reports keep their existing behavior. On an
unexpected exception, workers stop taking new jobs; in-flight runs finish and
persist their reports/traces before the exception propagates. A shared explicit
`run_id` is rejected for batches with multiple simulator requests.

## Verify

```sh
python -B -m unittest discover -s tests -q
```

Tests cover input-ordered returns despite out-of-order completion, worker/global
call limits, duplicate sharing, failure cleanup, validation before work,
multi-round serial/parallel equivalence, independent budgets/traces, native
requests, CLI, REST and official SDK MCP transports.
