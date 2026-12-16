# Strong scaling: 80 independent pump relations

Measured locally on macOS/arm64 with Python 3.13.16; full platform information and source hashes are in runs.json. Based on teammate optimization commit 6738951. Three trials per workload and worker count, fresh agent/database, fixed global call limits of eight; model cache disabled. Retained timing runs did not overlap this task's tests or package installation/build.

- [Measured table](SUMMARY.md), [CSV](summary.csv), [raw per-case timings/signatures](runs.json), [validation](validation.json).
- [PNG figure](scaling.png), [vector PDF](scaling.pdf).
- `local_dry_run` has no inserted waits/model. `scripted_io` uses artificial 10 ms provider and 50 ms model waits and copies synthetic fixture evidence through real validation. Every scripted batch still executes 80 fixture-model calls; this is no claim of online LLM speed or scientific accuracy. Requests are schema-valid; evidence remains draft/synthetic and ready remains false.
- All 1,920 case runs preserve per-case semantic signatures across worker counts/trials. Startup is excluded and separately recorded. p95 completion includes queueing; p95 service covers the worker's full single-run call. Error bars show min/max trial ranges.

From the repository literature_agent directory:

```sh
PYTHONHASHSEED=0 python -B benchmarks/strong_scaling.py --out /path/to/new-results --trials 3
python benchmarks/plot_strong_scaling.py /path/to/new-results
```

The optional Matplotlib dependency is available as `.[benchmark]`. Full protocol and scheduling semantics: [../STRONG_SCALING.md](../STRONG_SCALING.md).
