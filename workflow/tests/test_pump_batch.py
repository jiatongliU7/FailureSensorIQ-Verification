import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch


from workflow.pump_batch import (
    ROOT,
    DocumentFirst,
    FrozenIndex,
    Settings,
    prefix_metrics,
)

# Import after the source checkout bootstrap.
from literature_agent.core import SCHEMA, make_messages
from literature_agent.documents import document


class BatchIntegration(unittest.TestCase):
    def test_vllm_request(self):
        cfg = Settings(
            model_backend="openai_compatible",
            model="Qwen/Qwen2.5-7B-Instruct",
            model_base_url="http://127.0.0.1:8000/v1",
            model_key_env="PUMP_VLLM_KEY",
        )
        fake = Mock()
        fake.json.return_value = {
            "choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}]
        }
        model = DocumentFirst(cfg, transport=fake)
        doc = document("p", "Pump", "The pump ran at 25 Hz.")
        for claim in ("first", "second"):
            messages = make_messages(claim, "", [doc])
            result = model.generate(messages, SCHEMA)
            self.assertEqual(result.usage["layout"], "document_first")
            args, kw = fake.json.call_args
            self.assertEqual(args[0], "http://127.0.0.1:8000/v1/chat/completions")
            body = kw["payload"]["messages"][-1]["content"]
            self.assertEqual(json.loads(body), json.loads(messages[-1]["content"]))
            self.assertEqual(next(iter(json.loads(body))), "documents")
            self.assertEqual(kw["payload"]["response_format"]["type"], "json_schema")

    def test_telemetry(self):
        with patch("workflow.pump_batch.urlopen") as conn:
            conn.return_value.__enter__.return_value.read.return_value = (
                b'vllm:prefix_cache_hits_total{model_name="q"} 3.0\n'
                b'vllm:prefix_cache_queries_total{model_name="q"} 20.0\n'
            )
            self.assertEqual(
                prefix_metrics("http://localhost:8000/v1")[
                    "vllm:prefix_cache_hits_total"
                ],
                3,
            )
        with self.assertRaises(ValueError):
            prefix_metrics("http://example.org/v1")

    def test_frozen_index(self):
        docs = [
            document("d" + str(n), "Pump paper", f"Pump fault {n}") for n in range(2)
        ]
        idx = FrozenIndex(
            [dict(question_id="a", claim="Pump", asset="pump")], {"a": docs}, False
        )
        self.assertEqual({d["id"] for d in idx.search("pump", 2)}, {"d0", "d1"})

        with patch("workflow.pump_batch.LocalSearch", side_effect=AssertionError):
            scan = FrozenIndex(
                [dict(question_id="a", claim="Pump", asset="pump")],
                {"a": docs},
                False,
                indexed=False,
            )
            self.assertEqual(idx.search("pump", 2), scan.search("pump", 2))

    def test_shared_fft_native_adapter(self):
        import numpy as np
        from scipy.io import savemat

        bearing = dict(
            ballCount=8, ballDiameter_m=0.01, pitchDiameter_m=0.05, contactAngle_rad=0.0
        )
        state = dict(
            structure=dict(bearingStations_m=[0.15, 0.5]),
            operating=dict(speed_rad_s=50 * 2 * np.pi),
            bearing=[bearing, bearing],
        )
        n = 8193
        rng = np.random.default_rng(13)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            raw = folder / "case.mat"
            savemat(
                raw,
                dict(
                    c=state,
                    t=np.arange(n) / 32768,
                    state=rng.normal(size=(n, 9)),
                    acceleration=rng.normal(size=(n, 8)),
                ),
            )
            script = ROOT / "pump_simulator/src/python/case_features.py"
            for engine, file in [
                (sys.executable, "old"),
                (ROOT / "workflow/fft_python.sh", "new"),
            ]:
                call = subprocess.run(
                    [engine, script, raw, folder / file],
                    env=dict(os.environ, WORKFLOW_FEATURE_PYTHON=sys.executable),
                    check=True,
                    capture_output=True,
                )
            self.assertIn(b"Workflow shared spectrum", call.stderr)
            self.assertEqual(
                json.loads((folder / "old").read_text()),
                json.loads((folder / "new").read_text()),
            )
