# Pump80 on one NVIDIA L4

**Verify completed 80 attempts in 22m 16s with the optimizations enabled and
58m 54s with them disabled.** The combined speedup was **2.65×**, saving
36m 38s (62.2%). All 73 claims that completed in both runs had identical
literature and joint verdicts. Six claims failed in both runs and one failed
only in the control. Agreement with dataset labels remained 34/80.

## Paired results

| Metric | Serial control | Optimized |
|---|---:|---:|
| Active batch wall time | 3,534.05 s | 1,335.84 s |
| Attempted claims per minute | 1.36 | 3.59 |
| Model attempts | 236 | 235 |
| Supported | 9 | 9 |
| Refuted | 37 | 38 |
| Inconclusive | 27 | 27 |
| Execution errors | 7 | 6 |
| Decisive coverage | 46/80 (57.50%) | 47/80 (58.75%) |
| Label agreement across attempts | 34/80 (42.50%) | 34/80 (42.50%) |
| Label agreement among decisions | 34/46 (73.91%) | 34/47 (72.34%) |

**PA053** asks whether length measurement can detect pump misalignment.
The control synthesis cited an invalid sentence ID. In the optimized run,
literature abstained and the simulation supplied conditional counterevidence.
The joint verdict was REFUTED, while the reference label was SUPPORTED.
This additional decision did not improve label agreement. PA001, PA023,
PA048, PA051, PA057 and PA066 failed in both arms. Errors remain in the
denominator. No successful verdict switched polarity or moved to or from
INCONCLUSIVE between these two arms.

## What changed

| Component | Serial control | Optimized |
|---|---|---|
| Retrieval | Recompute BM25 each time | Precomputed postings and local query cache |
| Storage | New SQLite connection per operation | Connection reuse per request |
| Verify scheduling | One claim and one model slot | Groups of four, four model slots |
| vLLM prefix caching | Disabled, zero hits | 146,080 hits / 442,123 queried tokens (33.04%) |
| Model response cache | Disabled | Enabled with fresh storage, zero hits |

The document-first layout stayed fixed so the control received the same
source text in the same order. Each claim used the same frozen pair of
papers, and all 80 retrieved text digests matched. We compared the same
VM and GPU UUID across both arms, including after the restart. Both used
vLLM 0.31.0, Qwen2.5-7B-Instruct, BF16, temperature 0, a 4,096-token
generation limit, the same citation schema and the same judge. The two
runs used the same conditional Pump MCP archive at L3 and 25 °C.
Forty PDFs supplied ranked passages for 57 claims. The remaining 23 used
abstracts alone. The model did not read every page. Dataset labels were
used only for evaluation.

The optimized batch ran first on a service warmed by probe requests.
Its timer includes evidence loading, index construction and lookup checks
that prime the query cache. The control started on a fresh service and
resumed after claim 48 to accommodate a VM scheduling limit. The two
active intervals were 2,235.21 s and 1,298.84 s. Model startup, VM downtime,
paper downloads and independent Prepare work are excluded from both timings.
The control repeated input checks on resume. The run used one observation
per configuration, with slightly different generations and call counts.
This measures the combined configuration under these conditions. It
cannot isolate the contribution of any one optimization or establish a
statistically significant improvement in decision quality.

## Other runs

| Verify context | Seconds | Supported | Refuted | Inconclusive | Errors | Matches |
|---|---:|---:|---:|---:|---:|---:|
| [December 16 local baseline](../2026-12-16-pump80/) | 2,461.62 | 9 | 35 | 32 | 4 | 31 |
| December 17 local abstract pilot | 3,295.09 | 9 | 38 | 33 | 0 | 34 |
| Optimized L4, abstracts | 1,033.68 | 9 | 41 | 26 | 4 | 36 |
| Optimized L4, PDF passages when available | 1,335.84 | 9 | 38 | 27 | 6 | 34 |

The expanded L4 run differed from December 16 on 15 outcome statuses,
including errors. Hardware, retrieval, model and scheduling changed.
The local pilot predates the final document-ID constraint. These rows
provide context only. The controlled speedup above uses the two L4
expanded runs exclusively.

Prepare ran separately for 530.03 s with eight workers and four inference
slots. It made 160 calls, recorded 221 search-cache hits and returned 80
structurally valid requests. All 80 lacked required evidence. No new
simulation was launched. The archive already contains features, so raw
waveform FFT optimizations were outside the measured path. The dataset
measures general relationships. These model-conditional decisions require
independent physical validation, particularly for vibration.

## Audit and reproduction

Run `python3 verify.py` in this directory to recompute the reported paired
counts and speedup without a GPU. [Paired records](paired.json) include
input digests, evidence outcomes, error categories and the decision basis.
[Summary](summary.json) stores unrounded values. [Run metadata](runs.json)
and [expanded](cloud_expanded.json), [abstract](cloud_abstract.json) and
[local pilot](abstract.json) records support the historical comparisons.

The [runbook](../../PUMP80.md) describes how to rerun the workflow with
the original private evidence snapshot. This release omits full-text
passages, raw prompts, cloud identifiers and credentials.
