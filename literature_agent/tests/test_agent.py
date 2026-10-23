import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import tempfile
import threading
import unittest

from literature_agent.core import (
    OllamaClient, load_corpus, make_messages, retrieve, validate_decision, verify, write_report,
)

ROOT = Path(__file__).resolve().parents[1]


def model_output(verdict="SUPPORTED", doc_id="demo-motor-1", sentence_ids=None, stance="SUPPORTS"):
    return json.dumps({"verdict": verdict, "reason": "Evidence addresses the specified fixed-load experiment.",
        "evidence": [{"doc_id": doc_id, "sentence_ids": [1] if sentence_ids is None else sentence_ids,
                      "stance": stance, "conditions": ["fixed load"], "explanation": "The sentence reports the specified observation."}],
        "limitations": ["Other loads were not established."]})


class FakeClient:
    """Tests HTTP-independent mechanics, not actual LLM reasoning accuracy."""
    model = "test-fixture-not-a-real-model"

    def __init__(self, response=None):
        self.calls = 0
        self.response = model_output() if response is None else response

    def complete(self, messages):
        self.calls += 1
        self.messages = messages
        return self.response, {"input_tokens": 100, "output_tokens": 20, "cost_usd": None}


class AgentTests(unittest.TestCase):
    def setUp(self):
        self.docs = load_corpus(ROOT / "examples/demo_corpus.jsonl")

    def test_retrieval_prefers_motor_over_pump(self):
        ranked = retrieve("broken rotor bar stator current induction motor", self.docs, 2)
        self.assertEqual({d["id"] for d in ranked}, {"demo-motor-1", "demo-motor-2"})

    def test_dry_run_never_claims_verification(self):
        result = verify("rotor current", self.docs)
        self.assertEqual(result["status"], "dry_run")
        self.assertEqual(result["verdict"], "INCONCLUSIVE")
        self.assertEqual(result["evidence"], [])
        self.assertIsNone(result["metrics"]["input_tokens"])
        self.assertTrue(result["demo_only"])

    def test_no_candidates_does_not_call_model(self):
        client = FakeClient()
        result = verify("zzzxxyy", self.docs, client=client)
        self.assertEqual(result["status"], "no_candidates")
        self.assertEqual(result["verdict"], "INCONCLUSIVE")
        self.assertEqual(client.calls, 0)

    def test_exact_quotes_are_reconstructed_from_source(self):
        result = validate_decision(model_output(), self.docs)
        self.assertEqual(result["verdict"], "SUPPORTED")
        self.assertEqual(result["evidence"][0]["quotes"][0]["text"], self.docs[0]["sentences"][1])

    def test_fabricated_doc_or_sentence_is_rejected(self):
        for raw in [model_output(doc_id="invented"), model_output(sentence_ids=[999]),
                    model_output(sentence_ids=[-1]), model_output(sentence_ids=[True]),
                    model_output(sentence_ids=[1, 1])]:
            with self.subTest(raw=raw):
                result = validate_decision(raw, self.docs)
                self.assertEqual(result["verdict"], "INCONCLUSIVE")
                self.assertTrue(result["validation_errors"])

    def test_cannot_cite_document_not_retrieved(self):
        result = validate_decision(model_output(), [self.docs[2]])
        self.assertEqual(result["verdict"], "INCONCLUSIVE")

    def test_refutation_requires_contradictory_evidence(self):
        result = validate_decision(model_output(verdict="REFUTED"), self.docs)
        self.assertEqual(result["verdict"], "INCONCLUSIVE")
        valid = validate_decision(model_output(verdict="REFUTED", stance="CONTRADICTS"), self.docs)
        self.assertEqual(valid["verdict"], "REFUTED")

    def test_no_evidence_cannot_support_claim(self):
        data = json.loads(model_output())
        data["evidence"] = []
        self.assertEqual(validate_decision(json.dumps(data), self.docs)["verdict"], "INCONCLUSIVE")

    def test_conflicting_stances_trigger_abstention(self):
        data = json.loads(model_output())
        opposite = json.loads(model_output(doc_id="demo-motor-2", stance="CONTRADICTS"))["evidence"][0]
        data["evidence"].append(opposite)
        result = validate_decision(json.dumps(data), self.docs)
        self.assertEqual(result["model_verdict"], "SUPPORTED")
        self.assertEqual(result["verdict"], "INCONCLUSIVE")
        self.assertEqual(len(result["evidence"]), 2)

    def test_malformed_model_response_fails_closed(self):
        for raw in ["not JSON", "[]", "{}", '{"verdict":"SUPPORTED"}']:
            with self.subTest(raw=raw):
                result = verify("rotor current", self.docs, client=FakeClient(raw))
                self.assertEqual(result["status"], "invalid_model_output")
                self.assertEqual(result["verdict"], "INCONCLUSIVE")

    def test_scifact_corpus_compatible_and_gold_not_forwarded(self):
        row = {"id": 123, "title": "Motor current", "abstract": ["First.", "Second."],
               "label": "GOLD_LABEL_SENTINEL", "evidence": {"secret": "GOLD_EVIDENCE_SENTINEL"}}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "corpus.jsonl"
            path.write_text(json.dumps(row), encoding="utf-8")
            docs = load_corpus(path)
        self.assertEqual(docs[0]["id"], "123")
        self.assertEqual(docs[0]["text_source"], "abstract")
        prompt = json.dumps(make_messages("motor", "", docs))
        self.assertNotIn("GOLD_LABEL_SENTINEL", prompt)
        self.assertNotIn("GOLD_EVIDENCE_SENTINEL", prompt)

    def test_duplicate_document_ids_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.jsonl"
            row = json.dumps({"id": 1, "title": "x", "abstract": ["Text."]})
            path.write_text(row + "\n" + row, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate"):
                load_corpus(path)

    def test_context_limit_never_silently_truncates(self):
        with self.assertRaisesRegex(ValueError, "Context exceeds"):
            make_messages("rotor current", "", self.docs, max_chars=100)

    def test_report_and_provenance(self):
        client = FakeClient()
        result = verify("broken rotor bar stator current", self.docs, client=client)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["metrics"]["input_tokens"], 100)
        self.assertIsNone(result["metrics"]["cost_usd"])
        with tempfile.TemporaryDirectory() as tmp:
            paths = write_report(result, Path(tmp) / "report")
            self.assertEqual(json.loads(paths[0].read_text())["verdict"], "SUPPORTED")
            self.assertIn("SYNTHETIC DEMO", paths[1].read_text())
        altered = [dict(doc) for doc in self.docs]
        altered[0] = {**altered[0], "sentences": ["Different source text"]}
        second = verify("rotor current", altered)
        self.assertNotEqual(result["provenance"]["corpus_sha256"], second["provenance"]["corpus_sha256"])

    def test_ollama_http_contract_with_local_stub(self):
        received = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                received.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                body = json.dumps({"done": True, "message": {"content": model_output()},
                                   "prompt_eval_count": 42, "eval_count": 12}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            client = OllamaClient("test-model", f"http://127.0.0.1:{server.server_port}", timeout=2)
            result = verify("rotor current", self.docs, client=client)
            self.assertEqual(result["verdict"], "SUPPORTED")
            self.assertEqual(result["metrics"]["input_tokens"], 42)
            self.assertEqual(received[0][0], "/api/chat")
            self.assertFalse(received[0][1]["stream"])
            self.assertEqual(received[0][1]["format"]["type"], "object")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
