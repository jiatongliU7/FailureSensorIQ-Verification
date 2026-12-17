> Original report and individual records remain in the local archive. Original SHA-256: `20fc4a46a08381605c79269a403d981779a0719bcfc3780b1250a383b1c28d6d`.

# Stage 3 implementation checks

All 50 slots were processed. The OP07 L3 wear-ring case fell outside the valid domain and was excluded. This stage assessed implementation only.

This addendum belongs to V8-S3-G02-INTEGRATION-v1.2. Frozen directories and original failure records were preserved.

## OP07 root interval

The original 285–299.9997 rad/s interval was sampled at 257 points including the original 33. Maximization over each of 32 subintervals gave margins from 0.366849830 to 0.920136630 m. The maximum fell 0.079863370 m short of 1.00 m. Other guards passed. This numerical check provides no rigorous interval proof.

The unfiltered power root was 295.419237711 rad/s with margin 0.535016651 m and residual 4.18e-11 W. It fell inside the search interval but failed NPSH. It cannot serve as a valid operating point or final coupled output.

The record marks PARAMETER_OUT_OF_RANGE (NPSH) and condition_valid=false. Only this wear-ring condition was excluded. The primary variant and 1.00 m guard remain unchanged.

The interval plot remains in the local archive.

## OP09 and aggregate results

| Status | Slots |
|---|---|
|ZERO_PHYSICS_EQUAL_HEALTHY_REUSED|10|
|IMPLEMENTATION_CHECKS_PASS|38|
|IMPLEMENTATION_CHECKS_PASS_WITH_KNOWN_EXCEPTION|1|
|PARAMETER_OUT_OF_RANGE|1|

OP09 passed after three balance iterations, three-level refinement and an integration-point audit. The maximum constraint residual was 5.37996812e-08 N against 1e-5 N.

| Quantity | Difference between finest levels | Absolute budget |
|---|---|---|
|displacement_m|3.1184907087200564e-15|5e-08|
|tilt_rad|3.6909757138137676e-16|1.6666666666666668e-07|
|contact_peak_m|2.1651517384535524e-16|5e-08|
|mode_Hz|8.363351753359893e-07|0.1|

Displacement and compression differences approached floating-point precision without monotonic decline. They passed absolute budgets. The archived refinement record retains observed orders and differences.

The separate OP09 outer-race exception remains documented. No further parameter changes were made.

| Phase | Seconds |
|---|---|
| OP07 interval check |70.22689941666667|
| OP09 balance case |289.14103945833335|
| OP09 including three refinement levels |414.98442325|
|initialization_s|0.027624875|
|integration_s|181.34745541666666|
|balance_s|10.074812541666667|
|postprocess_s|75.36482133333334|
|storage_s|18.646467166666667|

## OP09 analytical checks

| Quantity | Analytical value at actual inputs | Simulated | Unit | Ratio | Within factor of three |
|---|---|---|---|---|---|
|annular return flow|0.001904755174074594|0.001904755174074594|m3/s|1.0|True|
|Gulich pressure energy|458.2065770532665|458.2065770532666|m2/s2|1.0000000000000002|True|

The preregistered return flow at healthy inputs was 0.00193167551387 m³/s. At the solved point it was 0.00190475517407 m³/s. The inputs differ.

Substitution into the same equation checks implementation only. The archive retains the preregistered estimate.

## Paths and evidence

Primary variants for the original 36 relations and expanded 80 cells remain unchanged. Wear-ring and angular variants are separate. The invalid condition stays outside the denominator. Four coast relations remain inconclusive. Missing oil paths remain unavailable.

The 118 prior checks and historical regression rely on existing receipts. New work covered the interval audit and OP09. Source hashes differed only in output routing. An empty test path could cause a MATLAB warning without changing physical function selection.

Parameters remain illustrative, realPumpValidated=false and CWRU evidence unchanged. This stage omitted screening, decisions and effect ratios.

The archived v0.1 coast proposal considered low-flow NPSHr extrapolation and fixed scenarios. Six high-flow conditions retained their exit rules. This stage added no coast code or runs.
