import json
import unittest
from jsonschema import Draft202012Validator
from pump_mcp.lookup import Archive, ROOT, output_validator


class RelationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.archive = Archive()

    def call(self, fault, sensor, op="OP01", temp=25, severity=3, experiment="steady"):
        return self.archive.call("get_sensor_response", dict(fault_type=fault, severity=severity,
            op=op, ambient_C=temp, experiment=experiment, sensors=[sensor]))["case"][sensor]

    def test_changed_relation_does_not_overwrite_nonresponsive_case(self):
        for fault, sensor, witnesses in (
            ("damaged_impeller", "pressure", ["OP06", "OP08", "OP09"]),
            ("mounting_fault", "vibration", ["OP07", "OP08", "OP09"])):
            cell = self.call(fault, sensor)
            a = cell["relation_assessment"]
            self.assertEqual(cell["verdict"], "NOT_DETECTABLE")
            self.assertEqual(a["old"]["physical_result"], "NOT_DETECTABLE")
            self.assertEqual(a["revised"]["relation_conclusion"], "CONDITIONAL_SUPPORT")
            self.assertEqual(a["revised"]["supported_conditions"], witnesses)
            self.assertTrue(a["changed"])
            self.assertTrue(a["case_in_scope"])
            self.assertTrue(a["is_post_hoc"])

    def test_reference_scope_does_not_transfer_to_other_cases(self):
        env = self.call("damaged_impeller", "pressure", temp=15)["relation_assessment"]
        self.assertFalse(env["case_in_scope"])
        coast = self.call("damaged_impeller", "pressure", op="OP03", severity=1,
                          experiment="coast")["relation_assessment"]
        self.assertFalse(coast["case_in_scope"])
        healthy = self.call("healthy", "pressure", severity=0)
        self.assertIsNone(healthy["relation_assessment"])
        self.assertEqual(healthy["relation_assessment_missing_reason"], "BASELINE_NO_FAULT_RELATION")

    def test_PA009_remains_inconclusive(self):
        a = self.call("bearing_damage", "temperature")["relation_assessment"]
        self.assertFalse(a["changed"])
        self.assertEqual(a["revised"]["relation_conclusion"], "INCONCLUSIVE")
        self.assertEqual(a["environment"]["status"], "未完成")
        self.assertEqual(len(a["environment"]["missing_or_uncertain"]), 18)

    def test_all_rows_validate_full_case_and_tool_output_schema(self):
        case_v = output_validator("case")
        output_v = output_validator("case_output")
        for row in self.archive.rows:
            for label, instance, validator in (("case", row, case_v), ("output", self.archive.call(
                "get_sensor_response", {k: row[k] for k in ("fault_type", "severity", "op", "ambient_C", "experiment")}), output_v)):
                errors = list(validator.iter_errors(instance))
                self.assertFalse(errors, f"{row['case_id']} {label}: " +
                                 "; ".join(f"{list(e.absolute_path)} {e.validator}" for e in errors[:3]))


if __name__ == "__main__":
    unittest.main()
