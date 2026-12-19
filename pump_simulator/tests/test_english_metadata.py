"""Check the display language without translating registered decision codes."""
import hashlib
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config"
HAN = re.compile(r"[\u3400-\u9fff]")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def strings(data, key=""):
    if isinstance(data, dict):
        for field, child in data.items():
            yield from strings(child, field)
    elif isinstance(data, list):
        for child in data:
            yield from strings(child, key)
    elif isinstance(data, str):
        yield key, data


class EnglishMetadata(unittest.TestCase):
    def test_saved_examples(self):
        for case in ("healthy", "unbalance_L1"):
            report = read(ROOT / "examples/results" / f"case_{case}_OP05.output.json")
            with self.subTest(case=case):
                fields = list(strings(report))
                self.assertEqual([k for k, v in fields if HAN.search(v)], ["coverage_class"])
                self.assertEqual(sum(k == "scope_note" for k, _ in fields), 45)
                self.assertTrue(all("Operating variability" in v for k, v in fields if k == "scope_note"))

    def test_locked_sources(self):
        for source, receipt, key in (
            ("case_path_map80.json", "case_path_provenance.json", "sha256"),
            ("case_steady_REGISTRATION.md", "case_steady_registration.json", "registration_sha256"),
        ):
            self.assertEqual(hashlib.sha256((CONFIG / source).read_bytes()).hexdigest(),
                             read(CONFIG / receipt)[key])

    def test_descriptions_cover_only_text(self):
        registry = read(CONFIG / "case_path_map80.json")
        en = read(CONFIG / "case_path_descriptions.en.json")
        self.assertEqual(set(en), {r["claim_id"] for r in registry})
        for row in registry:
            expected = {k for k, v in strings(row) if HAN.search(v)
                        and k not in {"coverage_class", "path_status"}}
            record = en[row["claim_id"]]
            self.assertEqual(set(record), expected, row["claim_id"])
            for value in record.values():
                self.assertIsInstance(value, str)
                self.assertTrue(value.strip())
                self.assertNotRegex(value, HAN)
