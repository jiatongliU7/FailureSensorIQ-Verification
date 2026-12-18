"""Verify the shipped severity split and detection counts without fitting models."""
import csv
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "round2"))
from experiment import prepare
from evaluate import replay, records
from models import Interpolator
import pandas as pd
from tables import counts


class RoundTwoDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, cls.data, cls.folds, _ = prepare()

    def test_actual_heldout_severity(self):
        rows = self.data["rows"]
        fold, = [f for f in self.folds if f["split"] == "B"]
        dev = [rows[i] for i in fold["train"] + fold["val"]]
        test = [rows[i] for i in fold["test"]]
        self.assertEqual(len(rows), 351)
        self.assertEqual(len(dev), 135)
        self.assertEqual({r["severity"] for r in dev}, {0, 1, 3})
        self.assertEqual({r["severity"] for r in test}, {2})
        self.assertEqual(len({(r["fault_type"], r["op"]) for r in test}), 63)
        self.assertTrue(all(r["ambient_C"] == 25 and r["fault_type"] != "bearing_damage"
                            for r in dev + test))

    def test_heldout_l2_interpolation(self):
        """Recompute the primary archived score without training or remote logging."""
        fold, = [f for f in self.folds if f["split"] == "B"]
        ids = fold["train"] + fold["val"]
        predictions = Interpolator(self.data, ids).predict(self.data["x"][fold["test"]])
        values, decisions = records(self.data, fold, "interpolation", 0, predictions, ids)
        frame = pd.DataFrame(values)
        primary = frame[frame.primary & ~frame.healthy_identity]
        self.assertTrue(primary.normalized_squared_error.notna().all())
        errors = primary.groupby(["sensor", "feature_key"]).normalized_squared_error.mean().pow(0.5)
        macro = errors.groupby(level="sensor").mean()
        self.assertEqual(len(macro), 7)
        self.assertEqual(round(macro.mean(), 4), 0.1517)
        self.assertEqual(len(decisions), 423)
        self.assertEqual(sum(d["truth_category"] == "NOT_DETECTABLE" for d in decisions), 411)
        self.assertTrue(all(d["correct"] for d in decisions))

    def test_qualified_decisions(self):
        self.assertEqual(replay(self.data)["exact_replayed_decisions"], 2178)

    def test_counts_match_archived_table_including_nulls(self):
        path = ROOT / "runs/v111_round2/detection_counts_25C.csv"
        with path.open(encoding="utf-8", newline="") as handle:
            expected = list(csv.reader(handle))
        actual = list(csv.reader(counts(self.data).to_csv(index=False).splitlines()))
        self.assertEqual(len(actual), 81)
        self.assertEqual(actual, expected)
