# Literature and simulation judgment

The judge evaluates one directional feature claim at specified conditions, such
as an OP05/L1 X-axis 1x acceleration increase. This is separate from the archived
80-relation, multi-operating-point detectability aggregation. An individual
feature result cannot replace that aggregation or establish real-device accuracy.

## Literature

1. Match the exact normalized input. Require a completed, non-demo report without
   execution errors. A completed search with no evidence is a valid abstention;
   an execution error is a failed stage, not evidence against the claim.
2. Consider only explicitly reviewed applicable evidence IDs. Exclude synthetic
   items and empty quotations. The literature agent reconstructs quotes from the
   retrieved source sentence IDs; the judge consumes that reviewed report.
3. Both SUPPORTS and CONTRADICTS among applicable evidence set an explicit conflict,
   including when the upstream verdict was already INCONCLUSIVE.
4. Otherwise, accept the upstream SUPPORTED/REFUTED verdict only if an applicable
   quotation has the matching stance. An upstream INCONCLUSIVE verdict is not
   upgraded just because a background mechanism has supporting language.

Quotation validity proves that the source text exists; it does not prove a correct
scientific interpretation. Review must check the asset, fault, feature, placement
and operating scope. The current real-paper excerpt describes general imbalance
mechanisms, without this project's OP05/L1/X-axis comparison. Scope review keeps
it as background and supplies no applicable evidence IDs for that exact claim.
Review records identify their origin, including assistant-assisted scope review;
they do not imply domain-expert or physical validation.

## Simulation

1. Both native responses must finish successfully. Match the specified healthy
   baseline, fault/severity, OP, ambient temperature, scenario, variant, interface
   and model revision. When source provenance is provided, compare implementation
   digests and resolved parameter scenarios too. A fresh native export requires
   this proof; compact historical previews are explicitly version-only replay.
2. Match the exact target feature, unit and measurement point. Require implemented,
   in-range, finite values, feature readiness and numerical qualification.
3. Require passed steady, fine-steady and window gates and feature-specific absolute
   errors inside their budgets. Missing errors never become zero.
4. Let delta = fault - healthy and E = e_healthy + e_fault. A configured threshold
   needs a positive T and a source. An explicit archive policy reads its stored
   threshold. The registered_ACC_ORD policy evaluates the frozen formula with
   qualified orthogonal readings and the registered Z design assumption. It
   records the formula/registry hash and propagates input errors into T bounds.
5. Require E <= 0.1 * T_low. Calculate
   r_low = max(0, |delta| - E) / T_high and
   r_high = (|delta| + E) / T_low. These are numerical-error bounds, not statistical
   confidence intervals or full model-parameter uncertainty envelopes.

| Interval | Detection | Directional model verdict |
|---|---|---|
| r_low > 1 | DETECTABLE | Expected direction: SUPPORTED; opposite: REFUTED |
| r_high < 1 | NOT_DETECTABLE | INCONCLUSIVE |
| Touches or crosses 1 | INCONCLUSIVE | INCONCLUSIVE |

A small response does not refute a directional increase claim. Relative percent
change alone also cannot establish detectability; a large percentage of a tiny
baseline can remain below the assumed instrument threshold.

`model_verdict` is conditional model evidence. The public simulation `verdict`
requires report- and feature-level real-pump validation plus physical and
intended-use validation. Archived lookup data and registered demo/Z assumptions
cannot supply that validation. The current model therefore cannot cast a
conclusive real-device vote, even when its internal directional result is strong.

MCP lookup adaptation checks linked baseline ID, matching model/code revision,
conditions, exact feature, unit/location, stored values/errors and budgets. It
retains warnings and export provenance. Interpolation lacks qualified error bounds
and cannot vote. A case-level measurement never inherits a separate post-hoc
aggregated relation verdict.

## Combine the qualified branch verdicts

| Literature | Public simulation | Final / basis |
|---|---|---|
| Internal applicable citation conflict | Any | INCONCLUSIVE / conflict |
| SUPPORTED | SUPPORTED | SUPPORTED / agreement |
| REFUTED | REFUTED | REFUTED / agreement |
| Opposing conclusive verdicts | Opposing | INCONCLUSIVE / conflict |
| Conclusive | INCONCLUSIVE | Literature verdict / literature_only |
| INCONCLUSIVE | Conclusive | Simulation verdict / simulation_only |
| INCONCLUSIVE | INCONCLUSIVE | INCONCLUSIVE / insufficient_evidence |

The runner independently reports BLOCKED/FAILED for missing prerequisites,
unsuccessful executions or unqualified numerical inputs. A scientific
INCONCLUSIVE can coexist with COMPLETED when both requested stages execute and
are evaluated correctly. Neither a zero process exit nor an INCONCLUSIVE label
alone proves complete acceptance. A replay never counts as a newly executed pair.

The real literature report and native simulation export retain run IDs, receipts,
errors, exact values, thresholds, interval bounds, review origin and the final
basis. Full acceptance is completion of the declared single-claim software path;
it does not certify a physical pump or a dataset-wide accuracy result.
