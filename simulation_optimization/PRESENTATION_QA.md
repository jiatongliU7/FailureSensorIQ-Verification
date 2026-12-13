# Presentation Q&A

**What did you personally change?**

I separated the peak lookup from spectrum construction so the X and Y axes can share a spectrum. I also built a process pool that dispatches independent files, with a choice of static blocks, FIFO, or longest inputs first. I compared these policies on identical real windows and added memory-constrained sensitivity analysis to the supplied scheduling replay.

**Why do you use 57 cases when there are 351 timings?**

The 351 entries record completed solver jobs. Only 57 distinct cases came with sensor windows. One window is stored in two formats, which gives us an independent check on the reader. The waveform and timing collections overlap for 18 cases.

**Where did the speedup come from?**

Serial NumPy to optimized serial SciPy takes 19.39 to 17.69 seconds. Keeping the SciPy implementation and using eight processes with static blocks brings that to 5.87 seconds. Starting the longer records first brings it to 5.21 seconds. The separate shared-spectrum microbenchmark should never be multiplied into the 3.72× result.

**Why start longer records first?**

The primary set includes three high-rate windows with about 1.32 million samples each, versus roughly 256,000 in most files. Jobs are ordered by N log2 N using only metadata. File type, compression, memory traffic and transform factorization also affect cost, so this ordering is a heuristic. Two processes actually performed slightly better with FIFO in this run.

**Why is eight processes less than twice as fast as four?**

Eight processes increased median demand to about 6.9 CPU cores and summed peak RSS to about 2.1 GiB. FFT worker time and read time also rose. These observations are consistent with contention and unequal task durations. They do not identify one definitive bottleneck. Four processes are a reasonable choice for one-off runs or shared hardware.

**How did you check correctness?**

All 58 decoded waveforms matched the provided reader. On this GCP machine every complex FFT bin matched the original, with 35,611,172 bins counted across the primary records. A different machine may produce small roundoff. The complete feature extractor was checked on both available full-state MAT files.

**Can you claim that the pump simulator is 3.72× faster?**

No. The timer starts after files are present and workers are ready, then includes file reads, projection, spectral processing and returning compact results. Previously recorded solver times support a separate scheduling what-if study. The MATLAB differential equations were never rerun.
