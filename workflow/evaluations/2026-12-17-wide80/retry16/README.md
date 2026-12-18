# Recovery of the 16 failed Pump80 claims

Only the 16 errors from the [adaptive run](../) were reprocessed. The other
64 records are unchanged. This is a combined result from two runs. It does
not estimate how the revised prompt would perform on a fresh set of 80.

| Joint outcome | Original 80 | Retry only | Combined 80 |
|---|---:|---:|---:|
| Supported | 9 | 1 | 10 |
| Refuted | 28 | 12 | 40 |
| Inconclusive | 27 | 3 | 30 |
| Error | 16 | 0 | 0 |
| Agreement with dataset labels | 26/80 | 8/16 | 34/80 |
| Agreement among decisive outputs | 26/37 | 8/13 | 34/50 |

All 12 new refutations came from the archived simulator alone. Literature
supported PA040 while simulation abstained. Both sources abstained on PA005,
PA015 and PA034. The retry matched the previous two-paper joint verdict on
all 16 claims. Label agreement among decisions fell from 70.3% to 68.0%.
Resolving execution failures increased coverage. It did not establish
stronger scientific evidence.

## What changed

Nine failures involved out-of-range citations at synthesis and four involved
duplicate sentence IDs at extraction. Each evidence item now cites one
sentence, with up to three items per response. A synthesis card contains
one quote, locally numbered zero. This limits the context available to
synthesis. The three remaining failures occurred near the 180-second
timeout. The new timeout is 360 seconds. The original validation and joint
decision rules still apply.

The rerun used Qwen2.5-7B-Instruct on a fresh NVIDIA L4 with four workers,
vLLM prefix caching, the same prepared paper pools and archived L3 pump
conditions at 25 °C. Verify took 765 seconds across 186 model calls.
All 186 response records passed prompt and citation checks. These checks
do not assess whether a quotation supports the interpretation. No new
physical simulation was launched.

[Retry details against the two-paper baseline](paired.json) ·
[Original and combined adaptive results by ID](merged.json) ·
[Summary](recovery.json)
