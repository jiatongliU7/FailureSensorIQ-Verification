# Adaptive retrieval on Pump80

Increasing the number of papers gave every claim access to article body
passages. It also increased execution errors and took 3.33 times as long
as the [two-paper L4 run](../2026-12-17-pump80-l4/). Both runs used
Qwen2.5-7B-Instruct and the same archived Pump MCP conditions. This run
used a new Google Cloud L4 instance, so the two runs are comparable by
hardware type only. Each configuration was measured once.

| Verify metric | Previous | Adaptive |
|---|---:|---:|
| Claims attempted | 80 | 80 |
| Claims with body text | 57 | 80 |
| Model calls attempted | 235 | 828 |
| Active wall time | 22m 16s | 74m 10s |
| Supported | 9 | 9 |
| Refuted | 38 | 28 |
| Inconclusive | 27 | 27 |
| Errors | 6 | 16 |
| Decisive answers | 47 | 37 |
| Agreement with dataset labels | 34/80 (42.5%) | 26/80 (32.5%) |
| Matches among the same 58 completed claims | 26 | 24 |

Each claim had 25 initial candidates. The 2,000 slots contain 639 distinct
raw source IDs in the release. The original pools yielded 637 keys using
the DOI when available and the source ID otherwise, preserving case and
formatting. The release omits DOI mappings for unselected candidates.
Neither count establishes the number of independent studies. OpenAlex supplied the first 44 pools. When
its shared quota ran out, Crossref and Europe PMC supplied the remaining
36. The first pass selected five articles. Twelve claims stopped with
decisive literature evidence and ten stopped with errors. The other 58
triggered a gap-specific local search of pre-fetched reserve records and
selected five additional articles each. Four reached a decisive literature
answer in round two, 48 reached the round limit and six ended with errors.

Of 690 selected article slots, 689 extraction inputs could be verified
from returned model records. They contained 296 PDF passages, 291 XML
body selections and 102 abstracts, from 243 distinct article identifiers.
One extraction and two synthesis requests failed at runtime. A further
nine claims had invalid sentence references and four had duplicate
sentence IDs. Invalid citations remained errors. No failed row was scored
as a negative or an abstention.

## Where the decision changed

The runs completed the same 58 claims without errors. Of these, 53 joint
decisions agreed. The other five are listed below. Each of the remaining
22 claims failed in exactly one run. Those status changes explain most
of the difference in overall agreement.

| Claim | Previous | Adaptive | Reference |
|---|---|---|---|
| PA016 | REFUTED | INCONCLUSIVE | REFUTED |
| PA035 | INCONCLUSIVE | SUPPORTED | REFUTED |
| PA039 | REFUTED | INCONCLUSIVE | REFUTED |
| PA058 | REFUTED | INCONCLUSIVE | REFUTED |
| PA078 | INCONCLUSIVE | REFUTED | REFUTED |

For PA078, mean shaft speed under unbalance, literature moved from
SUPPORTED to INCONCLUSIVE. The archive supplied conditional counterevidence,
so the joint rule retained REFUTED. This is limited to the tested model,
severity, operating points and instrument threshold. The dataset labels
are not independent physical measurements.

## Scope and audit

The run retained indexed retrieval, four concurrent Verify workers,
document-first prompts and vLLM prefix caching. The server reported
806,736 hits out of 2,310,961 queried prefix tokens (34.91%). Timings
exclude acquisition, preparation of local passage pools, server startup
and probes. Changes to candidate sources, ranking, extraction constraints,
article count and stopping policy prevent attributing the difference to
paper count alone. The simulator archive stayed fixed. No fresh MATLAB
simulation or separate Prepare benchmark was included.

See the [workflow instructions](../../WIDE.md) and [data and verification guide](../README.md#verify-the-results) for paired outcomes and source IDs.

[Follow-up on the 16 errors](retry16/) reports the selective rerun and keeps the original measurements above intact.
