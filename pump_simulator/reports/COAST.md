> The local archive retains the original report and individual records. Original SHA-256: `5081af1e32dd63e2225498875abcc97f9fe61bc2c44c6129976543bd19e7cde0`.

# Quasi-static coast-down results

All 54 runs across OP03, OP06 and OP09 reached 5% of initial speed under nine NPSHr scenarios and two inertias. The remaining six nominal points lacked a high-flow NPSHr reference and returned null t5. The 1 m margin and reference domain stayed fixed.

## Healthy event times and computation times

| Point | Nominal inertia t5 (s) | High inertia t5 (s) | Completed | Nominal runtime (s) |
|---|---:|---:|---:|---:|
|OP03|16.273399|31.753193|18/18|2.108|
|OP06|15.367803|30.338059|18/18|1.583|
|OP09|14.508192|28.985237|18/18|1.758|

The healthy curves remain in the local archive.

At fixed inertia all nine NPSHr scenarios gave identical times because they only affect eligibility. The model excludes cavitation feedback. Full sensitivity intervals remain unavailable.

| Point | Exit reason | Lowest qualified speed (rad/s) | Runtime (s) |
|---|---|---:|---:|
|OP01|NPSHR_REFERENCE_UNAVAILABLE|211.192225|0.235|
|OP02|NPSHR_REFERENCE_UNAVAILABLE|185.064727|0.316|
|OP04|NPSHR_REFERENCE_UNAVAILABLE|245.402384|0.168|
|OP05|NPSHR_REFERENCE_UNAVAILABLE|217.354074|0.286|
|OP07|NPSHR_REFERENCE_UNAVAILABLE|278.297940|0.118|
|OP08|NPSHR_REFERENCE_UNAVAILABLE|247.798920|0.246|

## L3 fault requests

Of 24 requests, six integrated blade damage or seal friction. The other 18 returned STRUCTURE_NOT_APPLICABLE with null t5. The blade path covers hydraulic trimming, mass and inertia. The seal path covers film friction only because the transient leakage port is missing.

| Path | Point | t5 (s) | Change from healthy (s) | Output class |
|---|---|---:|---:|---|
|blade|OP03|16.488620|+0.215221|Derived|
|face|OP03|17.477769|+1.204371|Mechanism proxy|
|blade|OP06|15.586125|+0.218322|Derived|
|face|OP06|16.515194|+1.147391|Mechanism proxy|
|blade|OP09|14.736707|+0.228515|Derived|
|face|OP09|15.604018|+1.095826|Mechanism proxy|

These nominal differences cannot substitute for full sensitivity intervals. TIME lacked a ready shared screening design at this stage. Both ratio limits remain null. The seal result stays a proxy regardless of magnitude.

| Relation | Fault | Dataset label | Physical result | Verdict |
|---|---|---|---|---|
|PA001|Outer-race defect|Positive|NO_MODELED_PATH|INCONCLUSIVE|
|PA011|Bearing clearance wear|Positive|NO_MODELED_PATH|INCONCLUSIVE|
|PA021|Blade tip loss|Positive|INCONCLUSIVE|INCONCLUSIVE|
|PA031|Uniform seal opening|Negative|INCONCLUSIVE|INCONCLUSIVE|
|PA041|Impeller eccentricity|Positive|NO_MODELED_PATH|INCONCLUSIVE|
|PA051|Coupling misalignment|Negative|NO_MODELED_PATH|INCONCLUSIVE|
|PA061|Reduced support stiffness|Negative|NO_MODELED_PATH|INCONCLUSIVE|
|PA071|Mass unbalance|Negative|NO_MODELED_PATH|INCONCLUSIVE|

## Acceptance and timing

All 82 component checks and 30 delivery checks passed. Nine cases used independent storage and step checks. The largest summed time error was 1.03656203e-06 s against 0.0081001 s per member, with a pair budget of 10% of 0.162002 s. The original 2-to-1 s refinement was limited by the 1 s output grid. A 0.5 s step check retained 1 s storage and preserved original receipts and parameters.

The 93 integrations included 60 healthy runs, six L3 runs and 27 numerical checks. This count excludes 18 structurally inapplicable requests. Completed runs took 1.235–2.108 s (median 1.518 s). The main batch took 126.212 s and the additional audit took 14.709 s. CASE_TABLE.csv records phase times.

Peak radial and axial residuals were 2.84e-14 and 5.68e-14 N. Rotational and thermal residuals were 8.17e-13 and 4.12e-13 W. No reverse flow or rotation was committed. Check-valve event times were preserved. The model omitted vibration windows, impact energy and dynamic-load proxies.

Healthy states were independently balanced. Parameters remain illustrative, realPumpValidated=false and CWRU scope unchanged. Use qualified OUTPUTS.json values. Raw MAT and CASE_TABLE records may contain invalid prefixes. SHA256SUMS and RAW_ARTIFACT_INDEX.json index the deliverables and raw results.

The later V8-S1-v1.4-TIME registration specifies independent sensitivity analysis. This run preceded Stage 5.
