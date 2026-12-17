# Pump MCP sensor service

## What this is

A local, read-only Python MCP service for **80 FailureSensorIQ relations and 381 archived pump cases (351 complete steady, 12 coast, 18 cancelled)**. It provides `get_relation_verdict`, `get_sensor_response` and `run_simulation` (`lookup_only`). Responses contain sensor features and relation verdicts, **not time series**. It does not execute simulations, MATLAB or cloud jobs.

Service **0.6.0**; model **V8-S1-v1.10-GCP-ENVFIX**; cases **MCP-V1.10-DATA-v0.3** plus **MCP-SEV-v0.4**; relations **FSIQ-V1.10-RELATIONS-v1.0**. Relation CSV/JSON and the case Parquet are in `data/`.

Exact matches return `source=lookup`. Missing in-range steady cases use the round-two winner, piecewise-linear interpolation, and return `source=interpolation` with signed changes and warnings. A refusal has no estimate and explains the reason. `run_simulation` remains exact-only. The 126 additional L1/L2 records are descriptive and do not change any of the 80 formal relations.

Source paths are relative to the archive. The recorded values are unchanged.

## Start

Python 3.12 is the tested version. From the repository root:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r pump_mcp/requirements.txt
.venv/bin/python -B -m pump_mcp.server
```

The declared NumPy runtime is required by PyArrow 26; use a clean environment
to avoid inheriting an older NumPy. For the MCP-to-judge integration, see
[the workflow runbook](../workflow/RUNBOOK.md).

Dependency installation needs internet access or local wheels; the running service and tests work offline. The server waits for MCP messages on stdin/stdout and opens no HTTP port. For a client launched in the repository root, use this configuration.

```json
{
  "mcpServers": {
    "pump": {
      "command": "./.venv/bin/python",
      "args": ["-B", "-m", "pump_mcp.server"],
      "cwd": "."
    }
  }
}
```

Example tool call: `get_relation_verdict(fault="damaged impeller", sensor="pressure or vacuum")` returns PA027. `model_version` defaults to v1.10. Run tests with:

```sh
.venv/bin/python -B -m unittest discover -s pump_mcp/tests -v
```

See [the interface](docs/INTERFACE.md) for inputs, units and examples, [case fields](docs/FIELD_DICTIONARY.json), [relation fields](docs/RELATION_FIELDS.json), and [output schemas](docs/output.schema.json).

## Limits

Parameters have not been validated against a physical pump. Vibration is being reevaluated under **V9-B**; these tables still use v1.10. Old and revised relation conclusions are retained: the revision was made **after seeing results**, to align with the requirements. Of 80 relations, 27 are inconclusive; this is not the same as 27 unmodeled relations. Missing outputs are null, not zero. Read [the relation interpretation guide](data/RELATIONS_README.md) before using verdicts.

Startup checks schemas, versions, row counts, unique keys and the grid/table digest. Build scripts, hash/provenance manifests and acceptance records stay in the local archive; this package has no dependency on them. The Python guard blocks network and child-process calls; it is not a security sandbox for untrusted code.
