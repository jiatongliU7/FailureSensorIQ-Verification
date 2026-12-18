import json
from pathlib import Path
import tempfile
import unittest
from workflow.wide_batch import config, WideAgent
from literature_agent.documents import document
from literature_agent.models import Completion


class Provider:
    name = "local"

    def search(self, query, limit):
        base = 0 if query == "centrifugal pump unbalance vibration" else 5
        return [
            document(
                str(i),
                f"Pump unbalance vibration study {i}",
                f"Pump vibration rose with unbalance in case {i}.",
            )
            for i in range(base, base + 5)
        ]


class Model:
    identity = model = "test"

    def __init__(self, abstain):
        self.abstain = abstain
        self.synth = []

    def generate(self, messages, schema):
        docs = json.loads(messages[-1]["content"])["documents"]
        if len(docs) > 1:
            self.synth.append(len(docs))
        verdict = "INCONCLUSIVE" if self.abstain else "SUPPORTED"
        ev = dict(
            doc_id=docs[0]["doc_id"],
            sentence_ids=[0],
            stance="BACKGROUND" if self.abstain else "SUPPORTS",
            conditions=[],
            explanation="Test reference",
        )
        return Completion(
            json.dumps(
                dict(
                    verdict=verdict,
                    reason="Test decision",
                    evidence=[ev],
                    limitations=[],
                )
            )
        )


class TestAdaptive(unittest.TestCase):
    def test_two_paths(self):
        for abstain in [True, False]:
            with tempfile.TemporaryDirectory() as folder:
                cfg = config(Path(folder), "http://localhost:8000/v1")
                model = Model(abstain)
                r = WideAgent(cfg, providers=[Provider()], model=model).verify(
                    dict(
                        claim="Pump vibration detects unbalance.",
                        asset="centrifugal pump",
                        fault="unbalance",
                        sensor="vibration",
                    )
                )
                self.assertFalse(r["errors"], r["errors"])
                self.assertEqual(len(r["rounds"]), 2 if abstain else 1)
                self.assertEqual(len(r["retrieved_documents"]), 10 if abstain else 5)
                self.assertEqual(model.synth, [5, 10] if abstain else [5])
                self.assertEqual(len(r["model_calls"]), 12 if abstain else 6)

    def test_citation_constraints(self):
        from unittest.mock import patch
        from workflow.wide_batch import WideModel, DocumentFirst
        from literature_agent.core import SCHEMA, SYSTEM

        with tempfile.TemporaryDirectory() as folder:
            cfg = config(Path(folder), "http://localhost:8000/v1")
            self.assertEqual(cfg.timeout, 360)
            model = WideModel(cfg)
            for sizes in ([7], [1, 1, 1], [1]):
                docs = [
                    {"doc_id": str(i), "sentences": [
                        {"sentence_id": j, "text": "sample"} for j in range(n)
                    ]}
                    for i, n in enumerate(sizes)
                ]
                messages = [{"content": SYSTEM}, {"content": json.dumps({"documents": docs})}]
                with patch.object(DocumentFirst, "generate", return_value=Completion("{}")) as send:
                    result = model.generate(messages, SCHEMA)
                    sent, schema = send.call_args.args
                    self.assertIn("one sentence per item", sent[0]["content"])
                    self.assertEqual(result.usage["wire_system"], sent[0]["content"])
                    self.assertEqual(messages[0]["content"], SYSTEM)
                    ids = schema["properties"]["evidence"]["items"]["properties"]["sentence_ids"]
                    self.assertEqual(ids["items"]["enum"], list(range(sizes[0])))
                    self.assertEqual((ids["minItems"], ids["maxItems"]), (1, 1))
            with self.assertRaises(ValueError):
                model.generate([{"content": json.dumps({"documents": []})}], SCHEMA)
