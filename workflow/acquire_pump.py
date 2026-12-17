"""Fetch public PDFs for the frozen Pump80 evidence pool. Retain source IDs and page locators."""

import hashlib
import json
import logging
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

import certifi

from .run import ROOT

sys.path.insert(0, str(ROOT / "literature_agent"))
from literature_agent.documents import pdf_document
from literature_agent.transport import fetch_public_pdf

os.environ.setdefault("SSL_CERT_FILE", certifi.where())
BASE = ROOT / "local_runs/pump80_joint_20261216"
OUT = ROOT / "local_runs/integrated"


def original():
    return {
        f.parent.name: json.loads(f.read_text())["retrieved_documents"]
        for f in sorted(BASE.glob("PA*/literature.json"))
    }


def key(doc):
    return hashlib.sha256(doc["id"].encode()).hexdigest()[:20]


def fetch(doc):
    target = OUT / "papers" / (key(doc) + ".json")
    if target.exists():
        return
    url = doc.get("pdf_url") or ""
    status = {"id": doc["id"], "title": doc["title"], "url": url, "result": "no_url"}
    if url and not doc.get("retracted"):
        try:
            data, final = fetch_public_pdf(
                re.sub("^http:", "https:", url), timeout=15, max_bytes=30000000
            )
            parsed = pdf_document(data, doc["title"], final, 200)
            if len(" ".join(parsed["sentences"])) < 1500:
                raise ValueError("Insufficient extractable text")
            status.update(
                result="pdf", document=parsed, sha256=hashlib.sha256(data).hexdigest()
            )
        except Exception as e:
            status.update(result="failed", error=str(e)[:160])
    target.write_text(json.dumps(status, ensure_ascii=False))
    print(doc["id"], status["result"], status.get("error", ""), flush=True)


if __name__ == "__main__":
    logging.disable(logging.WARNING)
    (OUT / "papers").mkdir(parents=True, exist_ok=True)
    docs = {x["id"]: x for pair in original().values() for x in pair}
    with ThreadPoolExecutor(5) as pool:
        list(pool.map(fetch, docs.values()))
