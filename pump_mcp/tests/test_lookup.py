import copy
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from jsonschema import Draft202012Validator, ValidationError
from pump_mcp.lookup import Archive, ROOT, DEFAULT_MODEL_VERSION, output_validator

QUERY = dict(fault_type="unbalance", severity=3, op="OP05", ambient_C=25,
             experiment="steady", sensors=["vibration", "power", "oil_debris"])


class LookupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.archive = Archive()
        cls.output_validator = output_validator("case_output")

    def test_real_case_and_applied_default(self):
        result = self.archive.call("get_sensor_response", QUERY)
        self.output_validator.validate(result)
        self.assertEqual(result["model_version"], DEFAULT_MODEL_VERSION)
        self.assertEqual(result["case"]["case_id"], "Pa6f4310bd63eb8062d73df08")
        self.assertEqual(result["case"]["vibration"]["r"], 1.5158272829045412)
        self.assertEqual(result["case"]["vibration"]["measurements"][0]["absolute_delta"], 0.061616217113460534)
        self.assertEqual(result["case"]["power"]["measurements"][0]["feature_numerical_error"], 0)
        self.assertIsNone(result["case"]["oil_debris"]["measurements"][0]["value"])
        self.assertFalse(result["simulation_executed"])

    def test_lookup_alias_and_no_mutation(self):
        first = self.archive.call("get_sensor_response", QUERY)
        self.assertEqual(first, self.archive.call("run_simulation", QUERY))
        self.assertEqual(first, self.archive.call("run_simulation", {**QUERY, "mode": "lookup_only"}))
        first["case"]["vibration"]["measurements"][0]["value"] = 123456
        self.assertNotEqual(self.archive.call("get_sensor_response", QUERY), first)

    def test_recovered_readings_unavailable_and_cancelled_are_distinct(self):
        for args, status in [({**QUERY, "severity": 1}, "NOT_AVAILABLE"),
                             ({**QUERY, "ambient_C": 15}, "FOUND"),
                             ({**QUERY, "fault_type": "bearing_damage", "ambient_C": 15}, "CANCELLED")]:
            result = self.archive.call("get_sensor_response", args)
            self.output_validator.validate(result)
            self.assertEqual(result["status"], status)
            self.assertFalse(result["simulation_executed"])
        missing = self.archive.call("get_sensor_response", {**QUERY, "ambient_C": 15})["case"]["vibration"]
        self.assertIsInstance(missing["measurements"][0]["value"], float)
        self.assertIsInstance(missing["r"], float)
        self.assertIsNone(missing["measurements"][0]["value_missing_reason"])

    def test_coast_is_not_confused_with_steady(self):
        args = dict(fault_type="damaged_impeller", severity=1, op="OP03", ambient_C=25,
                    experiment="coast", sensors=["coast_down_time"])
        result = self.archive.call("get_sensor_response", args)
        sensor = result["case"]["coast_down_time"]
        self.assertEqual(sensor["measurements"][0]["value"], 16.327648705561142)
        self.assertIsNone(sensor["r"])
        self.assertEqual(sensor["numerical_state"], "NOT_READY")
        self.assertEqual(self.archive.call("get_sensor_response", {**args, "experiment": "steady"})["status"], "NOT_AVAILABLE")

    def test_bad_inputs_cannot_start_compute_or_change_version(self):
        for name, args in [
            ("run_simulation", {**QUERY, "mode": "execute_async"}),
            ("get_sensor_response", {**QUERY, "model_version": "V9-B"}),
            ("get_sensor_response", {**QUERY, "model_version": None}),
            ("get_sensor_response", {**QUERY, "fault_type": "healthy"}),
            ("get_sensor_response", {**QUERY, "sensors": ["vibration", "vibration"]}),
            ("get_sensor_response", {**QUERY, "op": "OP10"}),
            ("get_sensor_response", {**QUERY, "path": "/tmp/other.parquet"}),
        ]:
            with self.subTest(name=name, args=args), self.assertRaises(ValidationError):
                self.archive.call(name, args)

    def test_all_exact_case_keys_are_reachable(self):
        ids = set()
        for row in self.archive.rows:
            args = {k: row[k] for k in ("fault_type", "severity", "op", "ambient_C", "experiment")}
            result = self.archive.call("get_sensor_response", args)
            self.assertEqual(result["case"]["case_id"], row["case_id"])
            ids.add(row["case_id"])
        self.assertEqual(len(ids), 255)

    def test_invalid_case_schema_is_rejected_without_a_manifest(self):
        import pyarrow as pa
        import pyarrow.parquet as pq
        with tempfile.TemporaryDirectory() as name:
            root = Path(name); (root / "data").mkdir(); (root / "docs").mkdir()
            for filename in ("tools.json", "docs/output.schema.json", "data/relation_results.json"):
                shutil.copyfile(ROOT / filename, root / filename)
            rows = copy.deepcopy(self.archive.rows)
            for row in rows:
                row.pop("op")
            pq.write_table(pa.Table.from_pylist(rows), root / "data/sensor_responses.parquet")
            with self.assertRaises(ValidationError):
                Archive(root)


if __name__ == "__main__":
    unittest.main()
