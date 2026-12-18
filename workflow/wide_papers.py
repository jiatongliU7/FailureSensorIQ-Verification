"""Build passage indexes from public PDFs. Never use title-only records as evidence."""

from concurrent.futures import ThreadPoolExecutor
import logging
import re
import time
from .wide_search import (
    W,
    CLAIMS,
    queries,
    read,
    OUT,
    save,
)


from .pump_batch import LocalSearch, key
from literature_agent.documents import pdf_document
from literature_agent.transport import fetch_public_pdf


def rank(c, docs, query):
    if not docs:
        return []
    index = LocalSearch(docs)
    ranks = index.search(query, len(docs))
    return sorted(
        ranks, key=lambda d: -d["retrieval_score"] * (1.06 if d.get("pdf_url") else 1)
    )


def fetch(doc):
    path = W / "papers" / (key(doc) + ".json")
    prior = OUT / "papers" / path.name
    if path.exists():
        return
    if prior.exists() and read(prior)["result"] == "pdf":
        save(path, read(prior))
        return
    url = doc.get("pdf_url")
    result = dict(id=doc["id"], result="unavailable")
    if url and not doc.get("retracted"):
        try:
            raw, final = fetch_public_pdf(
                re.sub("^http:", "https:", url), timeout=15, max_bytes=30000000
            )
            pdf = pdf_document(raw, doc["title"], final, 200)
            words = set(re.findall(r"[a-z]{4,}", doc["title"].lower()))
            lead = " ".join(pdf["sentences"][:85]).lower()
            if len(" ".join(pdf["sentences"])) < 1500 or (
                words and sum(w in lead for w in words) < 0.55 * len(words)
            ):
                raise ValueError("Insufficient text or title mismatch")
            result.update(result="pdf", document=pdf)
        except Exception as exc:
            result.update(result="failed", error=type(exc).__name__)
    save(path, result)
    print(doc["id"], result["result"], flush=True)


def candidates(c):
    p = read(W / "pools" / (c["question_id"] + ".json"))
    a, b = queries(c)
    return rank(c, p["first"], a + " " + b), rank(c, p["follow"], b + " " + a)


if __name__ == "__main__":
    logging.disable(logging.WARNING)
    seen = set()
    with ThreadPoolExecutor(6) as pool:
        for c in CLAIMS:
            path = W / "pools" / (c["question_id"] + ".json")
            while not path.exists():
                time.sleep(2)
            first, more = candidates(c)
            for d in first[:10] + more[:9]:
                if d["id"] in seen:
                    continue
                seen.add(d["id"])
                pool.submit(fetch, d)
    print("Finished", len(seen))
