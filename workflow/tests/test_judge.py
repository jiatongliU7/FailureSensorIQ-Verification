"""Offline review regressions for PR #5 at 8037b6f; no model execution.

The conflict test's validation flags are SYNTHETIC test inputs. They do not
assert that the archived pump model has been physically validated.
"""
import copy
import json
from pathlib import Path
import unittest

from workflow.judge import combine, literature_result, simulation_result, paired_detection

ROOT = Path(__file__).resolve().parents[2]
CLAIM = json.loads((ROOT / "workflow/op05_unbalance.json").read_text())
REPORTS = [json.loads((ROOT / "pump_simulator/examples/results" / name).read_text())
           for name in ("case_healthy_OP05.output.json", "case_unbalance_L1_OP05.output.json")]
FEATURE = "housing_x_1x_peak"


def pair():
    # Omit waveforms and other unrelated fields from test fixtures.
    fields = ("request", "interface_version", "model_revision", "execution_status",
              "run_status", "realPumpValidated", "numerical_gates")
    result = []
    for source in REPORTS:
        report = {key: copy.deepcopy(source[key]) for key in fields}
        report["outputs"] = {"vibration": {FEATURE: copy.deepcopy(source["outputs"]["vibration"][FEATURE])}}
        result.append(report)
    return result


def literature(verdict="SUPPORTED", opposing=False):
    claim = copy.deepcopy(CLAIM)
    claim["applicable_evidence_ids"] = ["fixture_support", "fixture_oppose"]
    evidence = [{"evidence_id": "fixture_support", "stance": "SUPPORTS",
                 "quotes": [{"text": "Synthetic branch-test quotation, not scientific evidence."}],
                 "synthetic_demo": False}]
    if opposing:
        evidence.append({"evidence_id": "fixture_oppose", "stance": "CONTRADICTS",
                         "quotes": [{"text": "Synthetic opposing branch-test quotation."}],
                         "synthetic_demo": False})
    return claim, {"input": claim["literature_input"], "status": "completed",
                   "verdict": verdict, "evidence": evidence, "errors": [], "demo_only": False}


def qualified_simulation():
    healthy, fault = pair()
    for report in (healthy, fault):
        report["realPumpValidated"] = True  # Synthetic branch coverage only.
        feature = report["outputs"]["vibration"][FEATURE]
        feature.update(realPumpValidated=True, physical_validation_state="VALIDATED",
                       use_validation_state="VALIDATED")
    spec = {**CLAIM["simulation"], "threshold": 0.001,
            "threshold_source": "Synthetic branch-test threshold; not a scientific registration."}
    return simulation_result(spec, healthy, fault)


class ReviewChecks(unittest.TestCase):
    def test_example_notes_are_english_and_inputs_are_unchanged(self):
        reports = pair()
        original = copy.deepcopy(reports)
        result = simulation_result(CLAIM["simulation"], *reports)
        self.assertEqual(reports, original)
        for record in result["feature_records"]:
            self.assertIn("Operating variability is excluded.", record["scope_note"])
            self.assertIn("design assumption", record["z_cross_axis_bound"]["reason"])
        self.assertNotRegex(json.dumps(result, ensure_ascii=False), r"[\u4e00-\u9fff]")

    def test_saved_example_remains_inconclusive(self):
        result = simulation_result(CLAIM["simulation"], *pair())
        self.assertAlmostEqual(result["relative_change"], 1.52, places=7)
        self.assertEqual(result["verdict"], "INCONCLUSIVE")

    def test_unvalidated_model_does_not_promote_final(self):
        spec = {**CLAIM["simulation"], "threshold": 0.001, "threshold_source": "test"}
        result = simulation_result(spec, *pair())
        self.assertEqual(result["model_verdict"], "SUPPORTED")
        self.assertEqual(result["verdict"], "INCONCLUSIVE")

    def test_mismatched_operating_point_rejected(self):
        healthy, fault = pair()
        fault["request"]["op"] = 8
        self.assertEqual(simulation_result(CLAIM["simulation"], healthy, fault)["verdict"], "INCONCLUSIVE")

    def test_missing_feature_does_not_become_zero(self):
        healthy, fault = pair()
        fault["outputs"]["vibration"][FEATURE]["value"] = None
        self.assertNotIn("delta", simulation_result(CLAIM["simulation"], healthy, fault))

    def test_failed_numerical_state_rejected(self):
        healthy, fault = pair()
        fault["outputs"]["vibration"][FEATURE]["numerical_state"] = "FAIL"
        self.assertNotIn("delta", simulation_result(CLAIM["simulation"], healthy, fault))

    def test_compatible_reviewed_literature_accepted(self):
        self.assertEqual(literature_result(*literature())["verdict"], "SUPPORTED")

    def test_completed_search_without_evidence_is_a_valid_abstention(self):
        claim, report = literature()
        report.update(status="no_evidence", evidence=[], verdict="INCONCLUSIVE")
        result = literature_result(claim, report)
        self.assertEqual(result["verdict"], "INCONCLUSIVE")
        self.assertIn("completed without usable evidence", result["reason"])

    def test_native_source_change_with_same_revision_label_cannot_vote(self):
        healthy,fault=pair()
        paths=['src/v8_run.m','src/vs_case.m','src/python/case_features.py']
        for report in (healthy,fault):report['provenance']={'files':[{'path':p,'sha256':'0'*64} for p in paths]}
        fault['provenance']['files'][0]['sha256']='1'*64
        spec={**CLAIM['simulation'],'threshold':.001,'threshold_source':'test'}
        result=simulation_result(spec,healthy,fault)
        self.assertEqual(result['error_code'],'MISMATCHED_NATIVE_SOURCE')
        self.assertNotIn('delta',result)

    def test_demo_literature_rejected(self):
        claim, report = literature()
        report["demo_only"] = True
        self.assertEqual(literature_result(claim, report)["verdict"], "INCONCLUSIVE")

    def test_direct_branch_disagreement_retained(self):
        self.assertEqual(combine({"verdict": "SUPPORTED"}, {"verdict": "REFUTED"}),
                         {"verdict": "INCONCLUSIVE", "basis": "conflict"})

    def test_upstream_inconclusive_with_opposing_evidence_must_not_promote(self):
        lit = literature_result(*literature("INCONCLUSIVE", opposing=True))
        sim = qualified_simulation()
        self.assertEqual(sim["verdict"], "SUPPORTED")
        self.assertEqual(combine(lit, sim)["verdict"], "INCONCLUSIVE")

    def test_locally_detected_citation_conflict_must_not_promote(self):
        lit = literature_result(*literature("SUPPORTED", opposing=True))
        self.assertIn("opposing evidence", lit["reason"])
        self.assertEqual(combine(lit, qualified_simulation())["verdict"], "INCONCLUSIVE")

    def test_threshold_equality_is_not_reliable_support(self):
        healthy, fault = pair()
        delta = fault["outputs"]["vibration"][FEATURE]["value"] - healthy["outputs"]["vibration"][FEATURE]["value"]
        spec = {**CLAIM["simulation"], "threshold": delta,
                "threshold_source": "Synthetic exact-boundary test, not a registration."}
        self.assertEqual(simulation_result(spec, healthy, fault)["model_verdict"], "INCONCLUSIVE")

    def test_paired_numerical_error_crossing_threshold_is_inconclusive(self):
        healthy, fault = pair()
        delta = fault["outputs"]["vibration"][FEATURE]["value"] - healthy["outputs"]["vibration"][FEATURE]["value"]
        error = sum(r["numerical_gates"]["window"]["combined_error"][FEATURE] for r in (healthy, fault))
        threshold = delta - error / 4
        self.assertLess(delta - error, threshold)
        self.assertLess(error, 0.1 * threshold)
        spec = {**CLAIM["simulation"], "threshold": threshold,
                "threshold_source": "Synthetic near-boundary test, not a registration."}
        self.assertEqual(simulation_result(spec, healthy, fault)["model_verdict"], "INCONCLUSIVE")



class IntervalChecks(unittest.TestCase):
    def test_interval_boundaries(self):
        probes = [
            (1.125, [.03125, .03125], None, "DETECTABLE"),
            (.875, [.03125, .03125], None, "NOT_DETECTABLE"),
            (.9375, [.03125, .03125], None, "INCONCLUSIVE"),
            (1.0625, [.03125, .03125], None, "INCONCLUSIVE"),
            (1, [0, 0], None, "INCONCLUSIVE"),
            (-1.25, [.03125, .03125], None, "DETECTABLE"),
            (1.125, [0, 0], [.875, 1.25], "INCONCLUSIVE"),
            (1.5, [.0625, .0625], None, "INCONCLUSIVE"),
            (1.5, [None, 0], None, "INCONCLUSIVE"),
            (1.5, [-.125, 0], None, "INCONCLUSIVE"),
        ]
        for delta, errors, bounds, expected in probes:
            with self.subTest(delta=delta, errors=errors, bounds=bounds):
                self.assertEqual(paired_detection(delta, 1, errors, bounds)["detection"], expected)

    def test_all_verdict_combinations(self):
        for lit in ("SUPPORTED", "REFUTED", "INCONCLUSIVE"):
            for sim in ("SUPPORTED", "REFUTED", "INCONCLUSIVE"):
                with self.subTest(literature=lit, simulation=sim):
                    expected = lit if sim == "INCONCLUSIVE" else sim if lit == "INCONCLUSIVE" else lit if lit == sim else "INCONCLUSIVE"
                    self.assertEqual(combine({"verdict": lit}, {"verdict": sim})["verdict"], expected)

    def test_missing_and_failed_gates_do_not_qualify(self):
        spec = {**CLAIM["simulation"], "threshold": .001, "threshold_source": "test"}
        for gate in ("steady", "fine_steady", "window"):
            healthy, fault = pair()
            fault["numerical_gates"][gate]["passed"] = False
            with self.subTest(gate=gate):
                self.assertEqual(simulation_result(spec, healthy, fault)["model_verdict"], "INCONCLUSIVE")
        for field in ("combined_error", "budget"):
            healthy, fault = pair()
            del fault["numerical_gates"]["window"][field][FEATURE]
            with self.subTest(field=field):
                self.assertEqual(simulation_result(spec, healthy, fault)["model_verdict"], "INCONCLUSIVE")

    def test_small_change_is_not_directional_refutation(self):
        spec = {**CLAIM["simulation"], "threshold": 1., "threshold_source": "test"}
        result = simulation_result(spec, *pair())
        self.assertEqual(result["detection"], "NOT_DETECTABLE")
        self.assertEqual(result["model_verdict"], "INCONCLUSIVE")

    def test_opposite_detectable_direction_is_refuted(self):
        spec = {**CLAIM["simulation"], "direction": "decrease", "threshold": .001, "threshold_source": "test"}
        result = simulation_result(spec, *pair())
        self.assertEqual(result["model_verdict"], "REFUTED")
        self.assertEqual(result["verdict"], "INCONCLUSIVE")

    def test_empty_and_synthetic_quotes_do_not_conflict(self):
        for change in ({"quotes": [{"text": "  "}]}, {"synthetic_demo": True}):
            claim, report = literature(opposing=True)
            report["evidence"][1].update(change)
            with self.subTest(change=change):
                result = literature_result(claim, report)
                self.assertFalse(result["conflict"])
                self.assertEqual(result["verdict"], "SUPPORTED")

if __name__ == "__main__":
    unittest.main(verbosity=2)
