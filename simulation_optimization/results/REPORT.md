# Parallel signal processing across 57 pump simulations

**The fastest configuration used 8 processes with size priority.** Median batch time across three runs fell from 19.39 s with serial NumPy to 5.21 s. Throughput rose from 2.94 to 10.93 cases/s. These measurements cover four-channel acceleration spectra and exclude MATLAB solves.

![Batch duration](performance.png)

## What changed

1. **Serial processing.** Single-threaded SciPy FFT and in-place mean removal together took 17.69 s, saving 8.8%.
2. **Scheduling with eight processes.** Static blocks took 5.87 s, FIFO took 5.72 s and longest-first scheduling took 5.21 s. Prioritizing longer waveforms saved 11.1% against static blocks and 8.9% against FIFO.
3. **Process count.** Increasing from four to eight workers reduced longest-first batch time from 5.64 to 5.21 s. For a single run, use 6.17 and 5.98 s including pool creation and warm-up. These exclude installation, download, cold reads and teardown.
4. **Separate envelope experiment.** Reusing one two-channel spectrum for both axes gave a median paired speedup of 1.99× across 57 cases with one run per method. All six peak records matched. The fixed 140 Hz input tests equivalence only. Do not multiply this speedup by the FFT result.

![Envelope comparison](envelope.png)

## Data and validation

The 58 files include MAT and HDF5 versions of healthy V9-B OP05. Each of the 57 primary cases has two X/Y stations. The timing pool combines old_controls (8), old_regression (1), rpm2070 (3), v110_nom (18) and v9b (27). Fault inference stays separate by group.

Checks covered hashes, channels, lengths and sampling rates. The primary cases contributed 35,611,172 complex bins. Maximum absolute spectral difference across all files was 0. See environment.json for MAT/HDF5 rounding. Only two MAT files support the full observe function. Both matched the reference throughout. Other files supply sensor channels only. Acceleration spectra and historical velocity RMS use different units and operators.

| FFT | Workers | Policy | Median s | Min s | Max s | Speedup | Cases/s | CPU cores | Peak summed RSS MiB |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| numpy | 1 | serial | 19.39 | 18.95 | 19.76 | 1.00 | 2.94 | 1.00 | 382.54 |
| scipy | 1 | serial | 17.69 | 17.53 | 17.90 | 1.10 | 3.22 | 1.00 | 340.10 |
| scipy | 2 | static | 10.86 | 10.66 | 10.93 | 1.79 | 5.25 | 1.75 | 816.98 |
| scipy | 2 | fifo | 9.51 | 9.20 | 9.58 | 2.04 | 5.99 | 1.98 | 840.69 |
| scipy | 2 | size | 9.60 | 9.29 | 9.73 | 2.02 | 5.93 | 1.98 | 865.45 |
| scipy | 4 | static | 6.21 | 6.21 | 6.83 | 3.12 | 9.18 | 3.33 | 1163.72 |
| scipy | 4 | fifo | 6.07 | 6.02 | 6.49 | 3.19 | 9.39 | 3.41 | 1308.29 |
| scipy | 4 | size | 5.64 | 5.62 | 5.68 | 3.44 | 10.11 | 3.93 | 1342.53 |
| scipy | 8 | static | 5.87 | 5.86 | 6.55 | 3.31 | 9.71 | 5.24 | 1645.92 |
| scipy | 8 | fifo | 5.72 | 5.57 | 5.81 | 3.39 | 9.96 | 5.73 | 1997.41 |
| scipy | 8 | size | 5.21 | 4.90 | 5.34 | 3.72 | 10.93 | 6.89 | 2109.11 |

Summed RSS may count shared memory twice. Three trials show observed variation without establishing statistical significance. Validation warmed the file cache. Timeline bars and gaps reflect measured task start and end times.

![Scaling](scaling.png)

![Task timeline](timeline.png)

## Scheduling replay with 351 historical records

Only 18 waveform cases matched historical timing keys. Replay reproduced 24 scenarios and added 48 at 32 and 64 GiB. With 100 GiB and eight workers, v1.10 took 62.30 h with batch barriers, 43.67 h with a dynamic queue and 43.40 h with fault priority. Priority saved another 0.62%. At 32 GiB, an outer-race task needs 22 GiB plus 10 GiB fixed overhead and must run alone. The replay holds historical task times fixed and cannot predict current VM charges.

## 45-second presentation script

I benchmarked four-channel acceleration processing on 57 distinct pump simulations. Each run reads the original files and preserves their sampling rates and FFT lengths. On an eight-vCPU Google Cloud VM, the median batch time fell from 19.39 to 5.21 seconds. To isolate scheduling, I held the process count at eight and compared static blocks, FIFO, and longer files first. Prioritizing longer files reduced elapsed time by 11.1 percent relative to static blocks. I checked every complex FFT bin against the reference. These measurements cover signal processing only. I evaluated solver scheduling separately by replaying historical timings.
