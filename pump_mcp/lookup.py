"""Exact local table lookup; no solver, network or process execution."""
from copy import deepcopy
import json
from pathlib import Path

from jsonschema import Draft202012Validator
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent
DEFAULT_MODEL_VERSION = "V8-S1-v1.10-GCP-ENVFIX"
SENSORS = (
    "coast_down_time", "fluid_leakage", "length_measurement", "oil_debris",
    "oil_leakage", "power", "pressure", "speed", "temperature", "vibration",
)
KEY = ("model_version", "fault_type", "severity", "op", "ambient_C", "experiment")


def output_validator(kind, root=ROOT):
    """Resolve bundled schemas locally; no network schema retrieval is needed."""
    schema = json.loads((Path(root) / "docs/output.schema.json").read_text())
    return Draft202012Validator({
        "$schema": schema["$schema"], "$defs": schema["$defs"],
        "$ref": f"#/$defs/{kind}",
    })


class Archive:
    """Load only the explicitly packaged local table and tool definitions."""

    def __init__(self, root=ROOT):
        root = Path(root).resolve()
        self.tools = json.loads((root / "tools.json").read_text())["tools"]
        self.validators = {}
        for tool in self.tools:
            Draft202012Validator.check_schema(tool["inputSchema"])
            self.validators[tool["name"]] = Draft202012Validator(tool["inputSchema"])
        self.rows = pq.read_table(root / "data/sensor_responses.parquet").to_pylist()
        if len(self.rows) != 255:
            raise ValueError("Expected the exact 255-row v1.10 archive")
        case_validator = output_validator("case", root)
        self.index = {}
        for row in self.rows:
            case_validator.validate(row)
            if row["model_version"] != DEFAULT_MODEL_VERSION or any(s not in row for s in SENSORS):
                raise ValueError("Unexpected model version or sensor columns")
            key = tuple(row[k] for k in KEY)
            if key in self.index:
                raise ValueError("Duplicate archive query key")
            self.index[key] = row
        self.export_version = self.rows[0]["export_version"]
        self.relations = json.loads((root / "data/relation_results.json").read_text())
        if len(self.relations) != 80:
            raise ValueError("Expected exactly 80 original FailureSensorIQ relations")
        relation_validator = output_validator("relation", root)
        self.relation_index = {}
        for row in self.relations:
            relation_validator.validate(row)
            key = (row["fault"], row["sensor"])
            if key in self.relation_index or row["model_version"] != DEFAULT_MODEL_VERSION:
                raise ValueError("Invalid relation identity or model version")
            self.relation_index[key] = row
        if len({r["claim_id"] for r in self.relations}) != 80:
            raise ValueError("Duplicate relation claim_id")

    def call(self, tool_name, arguments):
        if tool_name not in self.validators:
            raise ValueError(f"Unknown tool: {tool_name}")
        if not isinstance(arguments, dict):
            raise ValueError("Tool arguments must be a JSON object")
        self.validators[tool_name].validate(arguments)
        if tool_name == "get_relation_verdict":
            return deepcopy(self.relation_index[(arguments["fault"], arguments["sensor"])])
        args = {"model_version": DEFAULT_MODEL_VERSION, **arguments}
        if tool_name == "run_simulation":
            args.setdefault("mode", "lookup_only")
            if args["mode"] != "lookup_only":
                raise ValueError("Only lookup_only is implemented")
        selected = args.get("sensors", SENSORS)
        row = self.index.get(tuple(args[k] for k in KEY))
        result = {
            "export_version": self.export_version,
            "model_version": DEFAULT_MODEL_VERSION,
            "status": "NOT_AVAILABLE",
            "simulation_executed": False,
            "case": None,
            "warnings": [],
            "available_alternatives": [],
        }
        if row is None:
            result["warnings"].append(
                "Exact combination is absent. No simulation, interpolation or version substitution was performed."
            )
            result["available_alternatives"] = [
                {k: r[k] for k in ("fault_type", "severity", "op", "ambient_C", "experiment", "status")}
                for r in self.rows
                if all(r[k] == args[k] for k in ("fault_type", "op", "ambient_C"))
            ]
            return result
        result["case"] = deepcopy({k: v for k, v in row.items() if k not in SENSORS or k in selected})
        missing = any(
            m["value_missing_reason"] == "LOCAL_ARCHIVE_MISSING"
            for s in selected for m in row[s]["measurements"]
        )
        result["status"] = "CANCELLED" if row["status"] == "CANCELLED" else "PARTIAL" if missing else "FOUND"
        result["warnings"].append(
            "Instrument detectability only; normal operating variability is not included. "
            "Model is not experimentally validated for EBARA."
        )
        if missing:
            result["warnings"].append("Absolute feature unavailable in local archive; frozen paired metrics are retained.")
        if row["experiment"] == "coast":
            result["warnings"].append("t5 is descriptive; formal TIME conversion is NOT_READY and r is null.")
        if row["status"] == "CANCELLED":
            result["warnings"].append("Cancelled because computation cost was too high; no sensor result exists.")
        return result
