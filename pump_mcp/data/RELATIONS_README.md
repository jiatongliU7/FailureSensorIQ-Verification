# Pump relation results for the team

**Table:** `relation_results.csv` or `relation_results.json` (80 rows, one per relation). **Release:** `FSIQ-V1.10-RELATIONS-v1.0`. **Model:** `V8-S1-v1.10-GCP-ENVFIX`. **Decision rule:** `V1.10-AGGREGATION-v2.0-POSTHOC`. Both files preserve the original FailureSensorIQ fault and sensor names and PA001–PA080 identifiers; 36 source labels are related and 44 are unrelated.

**Unmodeled does not mean unrelated.** An absent mechanism, an unqualified measurement conversion, a mechanism proxy, or insufficient numerical evidence produces `INCONCLUSIVE`. Null/blank is unavailable, not zero. Coverage and path status explain these cases. The original dataset label is retained independently of the simulation result.

**Conditional counterevidence is narrow.** Results refer to this model, its registered highest fault severity L3, nominal 25 C conditions and specified instrument precision. With at least three valid conditions, any reliable above-threshold observation gives conditional support at the listed OPs; counterevidence requires all valid observations to be reliably below threshold. Other outcomes are inconclusive. Temperature retains its original 15/35 C environment veto; PA009 remains inconclusive because its environment check is incomplete. These are not universal statements about pumps or evidence that dataset labels are wrong.

The rule was revised **after seeing the historical results**, to align with section 7 of the requirements. Old majority-rule results remain in separate columns. Only PA027 and PA070 change to conditional support. `dataset_agreement` compares the result with the source related/unrelated label; it is not a real-pump validation score.

**Vibration is under separate V9-B reassessment.** This table contains only v1.10 results. V9-B and the 2070 rpm experiments are excluded. Normal operating variability and parameter uncertainty are not included in the instrument threshold; displacement/length conclusions depend on the defined measurement.

**This table is versioned and will be updated.** Cite its release, model and decision-rule identifiers when sharing results. Retain earlier versions when comparing revisions.

`r` is the absolute fault-minus-healthy feature change divided by its instrument threshold, not a fault/healthy amplitude ratio. Its minimum, median and maximum use finite valid observations among OP01–OP09. Numerical bounds are not statistical confidence intervals. Detectable OP details give actual fault and paired healthy speed (rpm) and flow (m³/h); range columns summarize fault-state extrema. They do not establish continuous validity between tested points. Empty OP lists have null ranges. Coast-down remains a separate experiment with an unqualified formal TIME conversion.

Full fields: `../docs/RELATION_FIELDS.json`. Local lookup: `get_relation_verdict(fault="damaged impeller", sensor="pressure or vacuum")` returns PA027. The service never starts MATLAB, a simulation or a cloud job.
