# Pump MCP lookup service

## What this is

A local, read-only Python MCP service for **80 FailureSensorIQ relations and 255 archived pump cases**. It provides `get_relation_verdict`, `get_sensor_response` and `run_simulation` (`lookup_only`). Responses contain sensor features and relation verdicts, **not time series**. It does not execute simulations, MATLAB or cloud jobs.

Service **0.5.0**; model **V8-S1-v1.10-GCP-ENVFIX**; cases **MCP-V1.10-DATA-v0.3**; relations **FSIQ-V1.10-RELATIONS-v1.0**. Relation CSV/JSON and the case Parquet are in `data/`.

## Start

Python 3.12 is the tested version. From the repository root:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r pump_mcp/requirements.txt
.venv/bin/python -B -m pump_mcp.server
```

Dependency installation needs internet access or local wheels; the running service and tests work offline. The server waits for MCP messages on stdin/stdout and opens no HTTP port. Configure an MCP client with:

```json
{
  "mcpServers": {
    "pump": {
      "command": "/ABSOLUTE/REPOSITORY/.venv/bin/python",
      "args": ["-B", "-m", "pump_mcp.server"],
      "cwd": "/ABSOLUTE/REPOSITORY"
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

Startup checks schemas, versions, row counts and unique keys. Build scripts, hash/provenance manifests and acceptance records stay in the local archive; this package has no dependency on them. The Python guard blocks network and child-process calls; it is not a security sandbox for untrusted code.
