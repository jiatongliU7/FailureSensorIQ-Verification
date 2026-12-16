# Pump80 joint evaluation — December 16, 2026

Recorded results, not a passing quality gate. All 80 relations were attempted:
9 SUPPORTED, 32 INCONCLUSIVE, 35 REFUTED and 4 ERROR. Source-label agreement is
31/80 (38.75%); agreement among 44 conclusive outputs is 31/44 (70.45%), with
55% conclusive coverage. The 32 inconclusive results include 23 insufficient-evidence
cases and 9 conflicts. Errors remain errors and are not counted as abstentions.

- [Per-relation CSV](workflow_results.csv)
- [Complete statistics](workflow_summary.json)
- [Branch attribution](attribution.json)
- [Semantic spot check](semantic_spot_check.json)
- [Run configuration](run_config.json) and [provenance/checksums](manifest.json)

## Execution and scoring

The batch first fetched all 80 archived relation summaries using the pump MCP
`get_relation_verdict` tool. It then made fresh local Ollama qwen3:4b calls over
OpenAlex-retrieved abstracts: one query, up to two selected abstracts, at most
three model calls per relation. Two relation workers shared one model-inference
slot. There were 237 model calls, zero model-report cache hits, and 80 unique
literature run IDs. Total batch wall time was approximately 41 minutes.

The batch mapped CONDITIONAL_SUPPORT to SUPPORTED and
CONDITIONAL_COUNTEREVIDENCE to REFUTED, then used the shared judge combination
function: one qualified conclusive branch decides, opposing conclusions conflict,
and two abstentions remain inconclusive. Literature scope assessment was model-only,
not independent human review. Execution failures blocked the affected rows.

This adapter evaluates generic relation claims using archived aggregate results;
it is not an execution of the unchanged single-feature `auto.sh` entry point.
The recorded code revision and configuration describe this historical run, not
necessarily the latest main branch. No new MATLAB simulation was used.

Reference labels are the repository's original 36 related / 44 unrelated labels,
not independent experimental gold. INCONCLUSIVE and ERROR do not match binary
labels in the strict score. A label match does not establish valid scientific
reasoning or physical-pump accuracy. The 260 passing Python tests verify software
contracts and regressions, not the correctness of these scientific outputs.

## Findings and limits

All 13 conclusive final label mismatches are simulation-only REFUTED predictions
against related reference labels. Their archived changes are below registered
instrument thresholds at the modeled L3/tested operating points. Mapping that
conditional result directly to rejection of a generic detectability relation is
a scope mismatch; this score does not establish that the numerical solver is wrong.

Literature produced 13 support votes, 63 abstentions and 4 invalid-output errors.
Only limited abstracts were examined. PA006 illustrates an unsupported scope or
inference even though its raw literature label matches the source label. No raw
outputs were edited to improve the score. PA015, PA016, PA031 and PA068 failed
citation/reference validation and are retained as errors.

The complete per-case model receipts and raw reports remain in the local run
archive. These published summaries alone are not a complete reproducibility bundle.
