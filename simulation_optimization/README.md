# Parallel pump signal processing

This standalone experiment targets the four-channel acceleration spectrum and the dual-axis envelope operator. It also replays a separate trace of solver jobs. No MATLAB license, API key or solver execution is needed.

## Results on 57 real cases

**Contributor:** [JoyE-0705](https://github.com/JoyE-0705)

On a Google Cloud e2-standard-8 VM, processing 57 four-channel acceleration records took **5.21 s** with eight processes and longer files first, down from **19.39 s** with serial NumPy. All **35,611,172 complex FFT bins** from the 57 primary records matched on this machine. This measures the signal processing stage only. The MATLAB solver was not rerun.

| Method | Median batch time | Cases/s | Speedup |
|---|---:|---:|---:|
| Serial NumPy | 19.39 s | 2.94 | 1.00× |
| Serial SciPy with in-place centering | 17.69 s | 3.22 | 1.10× |
| Four processes, longer files first | 5.64 s | 10.11 | 3.44× |
| Eight processes, static blocks | 5.87 s | 9.71 | 3.31× |
| Eight processes, dynamic FIFO | 5.72 s | 9.96 | 3.39× |
| Eight processes, longer files first | 5.21 s | 10.93 | 3.72× |

![Batch timing and range for three trials](results/performance.png)

- **Scheduling.** With eight processes, longer files first reduced elapsed time by 11.1% relative to static blocks. The median includes file reads after cache warming and excludes pool startup. [Timeline](results/timeline.png) · [Scaling](results/scaling.png) · [All 33 runs](results/runs.csv)
- **Shared spectrum.** Reusing the first spectrum across axes produced a 1.99× median paired speedup in a separate envelope experiment. The two speedups must not be multiplied. [Paired measurements](results/envelope.png) · [Full MAT checks](results/local_mat_check.csv)
- **Simulation scheduling replay.** Reproduced 24 existing scenarios from 351 historical records and added 48 memory sensitivity scenarios. [Replay CSV](results/replay.csv)

[Detailed report and talk track](results/REPORT.md) · [Presentation Q&A](PRESENTATION_QA.md) · [Results table](results/summary.csv) · [Validation](results/validation.csv)

## Reproduce

From the repository root, run `cd simulation_optimization`. The unit tests and the following check of the archived results run without private input files.

```bash
python verify_results.py
```

Use Python 3.13 in a fresh environment. Supply the extracted private archive directory containing signals.csv, signals/ and scheduling/. Leave the source data unchanged. The scripts expect the December 12 snapshot with 58 files. Give every experiment a new output directory. Run without Python -O so integrity assertions are enabled.

```bash
python -m pip install -r requirements.txt
python -m unittest -v test_optimization
python run_all.py /path/to/pump_parallel_data /path/to/new_results
```

Run each stage separately if desired. The first command requires a fresh output folder. The remaining commands add their own result files.

```bash
python benchmark.py DATA OUT --repeats 3
python envelope.py DATA OUT
python mat_check.py DATA OUT
python replay.py DATA OUT
python summarize.py OUT
python figures.py OUT
```

Plotting uses Arial or DejaVu Sans when available. The reported measurements used GCP e2-standard-8 for benchmark.py and envelope.py. mat_check.py and the scheduling replay ran locally. Running everything locally reproduces the protocol, with timings specific to your hardware and libraries.

## Source boundary

- Based on FailureSensorIQ-Verification at 3ea72baee14ffa7e321ad953c3a47c0dbf57eb29. The team’s [case_features.py](../pump_simulator/src/python/case_features.py) is preserved in original_features.py as a frozen reference. Both feature modules retain the upstream implementation except for the changes documented in shared_fft.patch. shared_features.py extracts the peak-selection step from envelope_peaks so observe can reuse the first spectrum for the other axis. To integrate just that change, run git apply --check simulation_optimization/shared_fft.patch from the repository root and review the patch before applying. The experiment works without applying it.
- Input comes from the private pump_parallel_data_20261212.zip snapshot. Keep binary files, embedded paths, raw time series and case IDs outside the repository. Derived data for presentation uses zero-based signals.csv row numbers. Review derived outputs before any publication.
- Signal groups are distinct model configurations. They are pooled only to benchmark computation. Only 18 v110_nom cases have a timing key. Never infer an association from repeated case IDs. The 351 jobs represent separate timing coverage.
- benchmark.py implements the same acceleration projection, demeaning and single-sided FFT as read_fft.py. The two stations each have X and Y. Full-grid records omit the repeated endpoint. Antialiased 51.2 kHz records retain all samples. No padding or sample-rate conversion. The two MAT files are HDF5-based v7.3. The duplicate V9-B MAT is checked separately from the 57 primary records.
- Validation recomputes the SHA-256 of all signals, checks every complex bin against NumPy (absolute and relative tolerances both 1e-10) and compares the compact outputs of every timed pass to the first serial pass. peaks.json stores [frequency in Hz, unnormalized DFT magnitude] for the largest non-DC bin on each channel. These are not calibrated velocity features or detection verdicts.
- Benchmark wall time starts with prepared file paths, includes dispatch, file open, reads, projection, centering, transform, finite checks, peak extraction and compact results. It excludes data transfer, environment setup, validation, pool creation, summary writing and plotting. Validation warms the filesystem cache. Timings do not represent cold cloud startup. A pool is reused for three policies at each process count per trial. pool_setup_s is a shared cost, not per policy. Within numerical libraries each process uses one thread.
- The optimized serial method combines SciPy RFFT with in-place centering. Static uses balanced counts of contiguous files. FIFO dispatches one available file per task. Size priority dispatches large N log2 N first using only the manifest. No past elapsed test times are used. Workers open their own files. Input ordering is fixed, method order varies by trial. Timings are descriptive medians, not significance claims.
- runs.csv reports elapsed time, aggregated worker read and transform seconds, approximate CPU cores used (worker CPU time divided by elapsed time), and the largest sampled sum of RSS over parent and children at roughly 50 ms intervals. This sum can double count shared pages. Read time includes projection and validation. Worker times overlap. Intervals in timeline.csv show time inside tasks, excluding process startup.
- envelope.py runs one paired measurement per primary record, alternating method order by row parity with four concurrent workers. It uses actual station 1 signals and the upstream unit test’s 140 Hz diagnostic search frequency for all cases. It tests sharing a two-axis envelope spectrum. The frequency is not a case-specific fault estimate. mat_check.py compares the entire observe result, including true model-derived search frequencies, on the two files with complete state, acceleration and model fields. The comparison uses equality of JSON-serialized results.
- replay.py reimplements the supplied schedule constraints, including the 3-heavy limit, 10 GiB base, 22 GiB heavy and 4 GiB ordinary worker estimates. The first series separates three temperature batches only in the barrier baseline. The second series always respects the smoke gate and uses earlier L3 durations for priority. The service time includes worker and archive only once. 100 GiB is the supplied reference and 32/64 GiB are sensitivity scenarios. No measured CPU, I/O or memory contention is introduced by replay. The original 24 timings are checked to 0.00001 h.

## Results and additional checks

[Measured results](results/REPORT.md) include English narration, ranges, profiling, and three 16:9 charts. The supplied private archive is not included. Optional: python -B check_reader.py DATA OUT verifies the input adapter against the hash-pinned supplier read_fft.py. This is the source of reader_check.csv. Run python report.py OUT to regenerate the report after summarize.py and figures.py. Do not mix historical timing projections with cloud wall time. All timing comparisons in the supplied report refer only to this run.

The private input ZIP used for these results has SHA-256 4a01e56cc6dd334566cf0e0326af68bbafa1ebd4732edbc295a534c2259f2622. All files listed in its SHA256SUMS.txt passed before the run. The service-time replay includes archiving once. The three policies in the supplied reference trace are prior team work. Added evaluation covers memory sensitivity and real waveform processing.
