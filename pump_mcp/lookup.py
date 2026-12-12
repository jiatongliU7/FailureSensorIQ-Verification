"""Exact local lookup with a bounded, read-only fallback for sensor changes."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

from jsonschema import Draft202012Validator
import pyarrow.parquet as pq
from .estimate import prepare_query, estimate, reject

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
        if len(self.rows) != 381:
            raise ValueError("Expected 255 original and 126 additional records")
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
        self.export_version = "MCP-SEV-v0.4"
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
        self.grid=json.loads((root/'data/interpolation_grid.json').read_text())
        if self.grid['method']!='interpolation' or hashlib.sha256((root/'data/sensor_responses.parquet').read_bytes()).hexdigest()!=self.grid['source_table_sha256']:
            raise ValueError('Interpolation grid or source table mismatch')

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
        result = {
            "export_version": self.export_version,
            "model_version": DEFAULT_MODEL_VERSION,
            "status": "NOT_AVAILABLE",
            "simulation_executed": False,
            "case": None,
            "source": None,
            "estimate": None,
            "applicability": "NOT_APPLICABLE",
            "estimation_method": None,
            "warnings": [],
            "available_alternatives": [],
        }
        if tool_name=='get_sensor_response':
            args,denied=prepare_query(args,self.grid,result)
            if denied is not None:return denied
        row = self.index.get(tuple(args[k] for k in KEY))
        if row is None:
            if tool_name=='get_sensor_response':
                return estimate(args,self.grid,self.index,selected,result)
            result["warnings"].append(
                "Exact combination is absent. No simulation, interpolation or version substitution was performed."
            )
            result["available_alternatives"] = [
                {k: r[k] for k in ("fault_type", "severity", "op", "ambient_C", "experiment", "status")}
                for r in self.rows
                if all(r[k] == args[k] for k in ("fault_type", "op", "ambient_C"))
            ]
            return result
        if row['fault_type']=='mounting_fault' and row['severity']==3:
            gap=self.grid['reviewed_support_L3_gap_percent'].get(row['case_id'])
            if gap is None or gap < self.grid['guard_percent']:
                return reject(result,'NOT_APPLICABLE','Support modal clearance missing or below 20%.')
        result.update(source='lookup',applicability='ARCHIVED' if row['status']=='COMPLETE' else 'NOT_APPLICABLE')
        if row['batch']=='V1.11-SEV-L1L2':
            result['warnings'].append('Descriptive L1/L2 only. Formal relation results are restricted to the registered L3 scope.')
            if row['fault_type']=='mounting_fault':
                result['warnings'].append('No separate corrected L1/L2 modal review in this archive. Exclude any known near-resonance application.')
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
