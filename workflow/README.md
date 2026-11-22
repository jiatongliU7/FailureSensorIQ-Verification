# Literature and pump verification

Run the decision layer from the repository root with Python 3.11 or later.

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
reported stance without conflicting applicable citations.

## Connect a simulation pair

Use the simulator's case entry point to generate healthy and fault responses
with matching operating point, ambient temperature, scenario, variant and
model revision. Configure the target feature, measurement point, unit and
expected direction in the claim file. Set `threshold` to a prespecified
positive absolute-change threshold in the feature unit and record its
derivation in `threshold_source`. The judge checks feature qualification,
reports the signed paired difference and applies the threshold symmetrically
to directional claims. A model verdict can feed the final decision when both
the response and the target feature carry the required real-pump validation.

Agreement yields the common verdict. Conflict yields `INCONCLUSIVE`.
A single qualified branch yields its verdict with `literature_only` or
`simulation_only` as the basis. Two inconclusive branches yield
`insufficient_evidence`.

For hybrid experiments, retain an independent simulation pair and record which
cited sources constrained each parameter of the separate hybrid run. This
command consumes saved reports. Parameter handoff and simulation execution
are performed upstream.
