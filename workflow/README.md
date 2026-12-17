# Literature and pump verification

See the [OP05 latency comparison and L4 profiling instructions](BENCHMARK.md).

Run the decision layer from the repository root with Python 3.11 or later.
For the exact branch rules and merge table, see [judgment logic](JUDGMENT.md).
For the integrated CLI, exact MCP adapter, dependency installation, preflight,
manual evidence review and native MATLAB execution, see [the runbook](RUNBOOK.md).

```sh
python3 workflow/judge.py \
  --claim workflow/op05_unbalance.json \
  --healthy pump_simulator/examples/results/case_healthy_OP05.output.json \
  --fault pump_simulator/examples/results/case_unbalance_L1_OP05.output.json
```

The report contains the two branch verdicts, the combined verdict and its basis,
the reviewed citation IDs and excerpts when available, and the matched simulation
values, feature metadata, and run IDs. Use `--output report.json` to save it.
The OP05 example has a positive delta of about 0.007857 m/s² and returns
`INCONCLUSIVE`. Its preset ACC_ORD criterion is a formula, so the example leaves
the numeric threshold unset. The simulated feature also lacks real-pump validation.

## Connect a literature report

Send the claim file's `literature_input` as the body field `claim` to the
literature service's `POST /v1/verify` endpoint. Save its JSON response and
pass it with `--literature literature-report.json`. Review the citation
scope against the claim conditions, sensor and feature before recording the
applicable evidence IDs in the claim file. The judge checks that the report
matches the configured claim and that the selected citations substantiate the
reported stance. Mixed applicable SUPPORTS and CONTRADICTS citations explicitly mark
a conflict, including when the upstream report is inconclusive. Empty quotations
and synthetic evidence do not qualify.

## Connect a simulation pair

Use the simulator's case entry point to generate healthy and fault responses
with matching operating point, ambient temperature, scenario, variant and
model revision. Configure the target feature, measurement point, unit and
expected direction in the claim file. Set `threshold` to a prespecified
positive absolute-change threshold in the feature unit and record its
derivation in `threshold_source`. The judge checks feature qualification,
reports the signed paired difference and accounts for the sum E of both runs'
absolute numerical errors. For fixed T, only |delta| - E > T is detectable;
|delta| + E < T is not detectable. Equality or overlap is inconclusive.
A change below threshold does not refute a directional claim. A detectable
change supports the expected direction or refutes it when opposite.

The native error adapter supports saved V8 window features. An additional exact
MCP archive adapter reads the recorded paired errors and optional archived threshold
under an explicit policy; it rejects interpolation and incompatible features. See
[the runbook](RUNBOOK.md) for its separate provenance and qualification contract. Both responses
must have passed `steady`, `fine_steady` and `window` numerical gates and
feature-specific `combined_error` values within their `budget`. Missing errors
never default to zero. Other observation types need their own error adapters.
Require E <= 0.1 * T_low. Optionally supply `threshold_numerical_bounds` as
`[T_low, T_high]` containing T; the ratio interval is
`[max(0, |delta| - E) / T_high, (|delta| + E) / T_low]`. These numerical
bounds do not establish sensor suitability or physical validity. A model verdict can feed the final decision when both
the response and the target feature carry the required real-pump validation.

Agreement yields the common verdict. Conflict between branches or within the
reviewed literature yields `INCONCLUSIVE` with basis `conflict`.
A single qualified branch yields its verdict with `literature_only` or
`simulation_only` as the basis. Two inconclusive branches yield
`insufficient_evidence`.

For hybrid experiments, retain an independent simulation pair and record which
cited sources constrained each parameter of the separate hybrid run. This
command consumes saved reports. Parameter handoff and simulation execution
are performed upstream.

## Regression tests

```sh
python3 -m unittest discover -s workflow/tests -v
```

Tests use saved OP05 examples and explicit synthetic controls for branch
validation. No model execution, provider calls or real-pump validation is implied.
