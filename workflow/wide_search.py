"""Acquire reproducible OpenAlex candidate pools and public article text for Pump80."""

import logging
import time
from concurrent.futures import ThreadPoolExecutor
from .pump_batch import ROOT, OUT, json, save, digest
from literature_agent.documents import deduplicate
from literature_agent.sources import RemoteSearch

W = OUT / "wide"
CLAIMS = [
    json.loads(x)
    for x in (ROOT / "literature_agent/hpml work/pump80.jsonl").read_text().splitlines()
]
ALIASES = dict(
    zip(
        [
            "coast down time",
            "length measurement",
            "oil debris",
            "pressure or vacuum",
            "oil leakage",
            "fluid leakage",
            "power",
            "temperature",
            "speed",
            "vibration",
        ],
        [
            "rotor deceleration",
            "displacement",
            "wear particles",
            "pressure pulsation",
            "lubricant loss",
            "leakage",
            "motor current",
            "thermal monitoring",
            "rotational speed",
            "vibration spectrum",
        ],
    )
)
FAULTS = {
    "damaged seals": "mechanical seal failure",
    "bearing damage": "bearing fault",
    "eccentric impeller": "impeller eccentricity",
    "misalignment": "shaft misalignment",
    "unbalance": "rotor imbalance",
    "damaged impeller": "impeller damage",
    "mounting fault": "mechanical looseness",
    "bearing wear": "worn bearing",
}


def queries(c):
    return [
        f"centrifugal pump {c['fault']} {c['sensor']}",
        f"centrifugal pump {FAULTS[c['fault']]} {ALIASES[c['sensor']]}",
    ]


def read(p):
    return json.loads(p.read_text())


def search(query):
    p = W / "queries" / (digest(query) + ".json")
    if p.exists():
        return read(p)
    for i in range(4):
        try:
            docs = RemoteSearch("openalex", timeout=22).search(query, 25)
            docs = [
                d for d in docs if not d.get("retracted") and d["title"] != "Untitled"
            ]
            save(p, docs)
            return docs
        except Exception as e:
            if i == 3:
                raise
            print("Retry", query, type(e).__name__, flush=True)
            time.sleep(3 * (i + 1))


def acquire(c):
    p = W / "pools" / (c["question_id"] + ".json")
    if p.exists():
        return
    first, second = queries(c)
    a = deduplicate(search(first))
    fallback = f"centrifugal pump {c['fault']} diagnosis"
    if len(a) < 25:
        a = deduplicate(a + search(fallback))[:25]
    b = deduplicate(a + search(second))[len(a) :]
    if len(b) < 8:
        b = deduplicate(
            a + b + search(f"pump {FAULTS[c['fault']]} condition monitoring")
        )[len(a) :]
    if len(b) < 8:
        b = deduplicate(
            a + b + search(f"centrifugal pump {ALIASES[c['sensor']]} monitoring")
        )[len(a) :]
    save(p, dict(first=a, follow=b[:25], queries=[first, second]))
    print(c["question_id"], len(a), len(b[:25]), flush=True)


if __name__ == "__main__":
    logging.disable(logging.WARNING)
    for d in ("queries", "pools", "papers", "selected"):
        (W / d).mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(acquire, CLAIMS))
