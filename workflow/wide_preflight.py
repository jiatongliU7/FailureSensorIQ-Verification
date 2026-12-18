"""Run all branches against deterministic abstentions without model charges."""

from collections import Counter
import json
from pathlib import Path
import tempfile
from .wide_batch import WideAgent, config, CLAIMS, AdaptiveIndex
from .wide_search import W, read
from literature_agent.models import Completion
from literature_agent.documents import deduplicate


class Empty:
    model = "check"
    identity = "no-evidence-check"

    def generate(self, messages, schema):
        return Completion(
            json.dumps(
                dict(
                    verdict="INCONCLUSIVE",
                    evidence=[],
                    reason="Not tested",
                    limitations=[],
                )
            )
        )


def main():
    idx = AdaptiveIndex(CLAIMS)
    with tempfile.TemporaryDirectory() as tmp:
        cfg = config(Path(tmp), "http://127.0.0.1:8000/v1")
        a = WideAgent(cfg, model=Empty(), providers=[idx])
        reports = a.batch(CLAIMS)
        for c, r in zip(CLAIMS, reports, strict=True):
            q = c["question_id"]
            docs = r["retrieved_documents"]
            if (
                r["errors"]
                or len(r["rounds"]) != 2
                or len(docs) < 6
                or len(docs) > 10
                or len(deduplicate(docs)) != len(docs)
                or r["rounds"][0]["model_calls"] != 5
                or len(docs) != len(r["model_calls"])
            ):
                raise ValueError((q, r["errors"], len(docs), r["rounds"]))
            assert read(W / "selected" / (q + ".json"))["initial_count"] == 25
        print(
            "Forced follow-up", Counter(len(r["retrieved_documents"]) for r in reports)
        )
        print(
            "Sources",
            Counter(
                d["text_source"] for r in reports for d in r["retrieved_documents"]
            ),
        )


if __name__ == "__main__":
    main()
