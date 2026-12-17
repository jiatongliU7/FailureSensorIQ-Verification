"""Generate the English benchmark report from an experiment directory."""

import statistics
import sys
from pathlib import Path

from summarize import read

folder = Path(sys.argv[1])
s = read(folder / "summary.csv")
runs = read(folder / "runs.csv")
env = read(folder / "paired_envelope.csv")
e = statistics.median(float(r["old_s"]) / float(r["shared_s"]) for r in env)
v = read(folder / "validation.csv")
bins = sum(int(r["bins"]) for r in v if r["primary"] == "1")


def record(n, p, m="scipy"):
    return next(
        r for r in s if r["workers"] == str(n) and r["policy"] == p and r["mode"] == m
    )


def wall(n, p, m="scipy"):
    return float(record(n, p, m)["median_s"])


base = wall(1, "serial", "numpy")
single = wall(1, "serial")
best = min(s, key=lambda x: float(x["median_s"]))
a = wall(8, "static")
b = wall(8, "fifo")
c = wall(8, "size")
four = wall(4, "size")


def loaded(n):
    return statistics.median(
        float(r["pool_setup_s"]) + float(r["wall_s"])
        for r in runs
        if r["workers"] == str(n) and r["policy"] == "size"
    )


workers = best["workers"]
label = {
    "fifo": "FIFO",
    "size": "size priority",
    "static": "static blocks",
    "serial": "serial",
}[best["policy"]]
table = "\n".join(
    "| "
    + " | ".join(
        [r["mode"], r["workers"], r["policy"]]
        + [
            f"{float(r[k]):.2f}"
            for k in [
                "median_s",
                "min_s",
                "max_s",
                "speedup",
                "cases_s",
                "mean_cores_median",
                "median_peak_sum_RSS_MiB",
            ]
        ]
    )
    + " |"
    for r in s
)
doc = f"""# Parallel signal processing across 57 pump simulations

**The fastest configuration used {workers} processes with {label}.** Median batch time across three runs fell from {base:.2f} s with serial NumPy to {float(best["median_s"]):.2f} s. Throughput rose from {57 / base:.2f} to {float(best["cases_s"]):.2f} cases/s. These measurements cover four-channel acceleration spectra and exclude MATLAB solves.

![Batch duration](performance.png)

## What changed

1. **Serial processing.** Single-threaded SciPy FFT and in-place mean removal together took {single:.2f} s, saving {(1 - single / base) * 100:.1f}%.
2. **Scheduling with eight processes.** Static blocks took {a:.2f} s, FIFO took {b:.2f} s and longest-first scheduling took {c:.2f} s. Prioritizing longer waveforms saved {(1 - c / a) * 100:.1f}% against static blocks and {(1 - c / b) * 100:.1f}% against FIFO.
3. **Process count.** Increasing from four to eight workers reduced longest-first batch time from {four:.2f} to {c:.2f} s. For a single run, use {loaded(4):.2f} and {loaded(8):.2f} s including pool creation and warm-up. These exclude installation, download, cold reads and teardown.
4. **Separate envelope experiment.** Reusing one two-channel spectrum for both axes gave a median paired speedup of {e:.2f}× across 57 cases with one run per method. All six peak records matched. The fixed 140 Hz input tests equivalence only. Do not multiply this speedup by the FFT result.

![Envelope comparison](envelope.png)

## Data and validation

The 58 files include MAT and HDF5 versions of healthy V9-B OP05. Each of the 57 primary cases has two X/Y stations. The timing pool combines old_controls (8), old_regression (1), rpm2070 (3), v110_nom (18) and v9b (27). Fault inference stays separate by group.

Checks covered hashes, channels, lengths and sampling rates. The primary cases contributed {bins:,} complex bins. Maximum absolute spectral difference across all files was {max(float(r["max_abs"]) for r in v):.3g}. See environment.json for MAT/HDF5 rounding. Only two MAT files support the full observe function. Both matched the reference throughout. Other files supply sensor channels only. Acceleration spectra and historical velocity RMS use different units and operators.

| FFT | Workers | Policy | Median s | Min s | Max s | Speedup | Cases/s | CPU cores | Peak summed RSS MiB |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
{table}

Summed RSS may count shared memory twice. Three trials show observed variation without establishing statistical significance. Validation warmed the file cache. Timeline bars and gaps reflect measured task start and end times.

![Scaling](scaling.png)

![Task timeline](timeline.png)

## Scheduling replay with 351 historical records

Only 18 waveform cases matched historical timing keys. Replay reproduced 24 scenarios and added 48 at 32 and 64 GiB. With 100 GiB and eight workers, v1.10 took 62.30 h with batch barriers, 43.67 h with a dynamic queue and 43.40 h with fault priority. Priority saved another 0.62%. At 32 GiB, an outer-race task needs 22 GiB plus 10 GiB fixed overhead and must run alone. The replay holds historical task times fixed and cannot predict current VM charges.

## 45-second presentation script

I benchmarked four-channel acceleration processing on 57 distinct pump simulations. Each run reads the original files and preserves their sampling rates and FFT lengths. On an eight-vCPU Google Cloud VM, the median batch time fell from {base:.2f} to {float(best["median_s"]):.2f} seconds. To isolate scheduling, I held the process count at eight and compared static blocks, FIFO, and longer files first. Prioritizing longer files reduced elapsed time by {(1 - c / a) * 100:.1f} percent relative to static blocks. I checked every complex FFT bin against the reference. These measurements cover signal processing only. I evaluated solver scheduling separately by replaying historical timings.
"""
(folder / "REPORT.md").write_text(doc, encoding="utf8")
