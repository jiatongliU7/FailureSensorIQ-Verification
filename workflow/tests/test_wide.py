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
