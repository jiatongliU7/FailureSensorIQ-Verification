"""Build a public, text-free paired evaluation from the private Pump80 records."""

import json
import argparse
from collections import Counter
from pathlib import Path
from .compare_pump import read, OUT, save
from .pump_batch import judge, digest


def stats(rows, seconds):
    n = len(rows)
    counts = Counter(r["verdict"] for r in rows)
    decisive = counts["SUPPORTED"] + counts["REFUTED"]
    matches = sum(r["reference"] == r["verdict"] for r in rows)
    return dict(
        n=n,
        wall_s=seconds,
        counts=dict(counts),
        matches=matches,
        decisive=decisive,
        coverage=decisive / n,
        agreement=matches / n,
        agreement_when_decided=matches / decisive if decisive else None,
        calls=sum(r["calls"] for r in rows),
    )


def fingerprint(raw):
    return digest([(d["id"], d["sentences"]) for d in raw["retrieved_documents"]])


def build(control, dest, timings):
    dest.mkdir(exist_ok=True, parents=True)
    fast = OUT / "cloud_expanded"
    original = read(fast / "results.json")
    slow = read(control / "results.json")
    items = slow["rows"]
    n = len(items)
    if not 0 < n <= 80 or len(original["rows"]) != 80:
        raise ValueError("Invalid record count")
    batch = n - n % 4
    if batch == 0:
        raise ValueError("Wait for the first group")
    fast_rows = original["rows"][:batch]
    fast_end = dict(timings)[batch]
    if batch == 80:
        fast_end = original["wall_s"]
    if n != batch:
        raise ValueError("Supply a snapshot ending on a complete group")
    a, b = [read(p / "settings.json") for p in (fast, control)]
    for k in (
        "model",
        "model_extra",
        "constrain_document_ids",
        "timeout",
        "top_k",
        "chunk_chars",
        "chunks_per_document",
        "max_model_calls",
        "response_format",
    ):
        if a[k] != b[k]:
            raise ValueError("Configuration mismatch: " + k)
    if b["max_model_concurrency"] != 1 or b["batch_workers"] != 1 or b["model_cache"]:
        raise ValueError("Invalid control")
    mcp = read(fast / "mcp.json")
    if read(control / "mcp.json") != mcp:
        raise ValueError("Changed archive")
    rows = []
    for x, y in zip(fast_rows, items, strict=True):
        q = x["question_id"]
        if q != y["question_id"] or x["reference"] != y["reference"]:
            raise ValueError(q)
        reports = [read(p / (q + ".json")) for p in (fast, control)]
        if fingerprint(reports[0]) != fingerprint(reports[1]):
            raise ValueError("Different evidence: " + q)
        pair = dict(
            id=q,
            reference=x["reference"],
            simulation=x["simulation"],
            evidence_sha256=fingerprint(reports[0]),
        )
        for name, r, report in zip(
            ("optimized", "control"), (x, y), reports, strict=True
        ):
            if judge(report["input"], report, mcp[q]) != r:
                raise ValueError("Judgment mismatch " + q)
            pair[name] = {k: r[k] for k in ("literature", "verdict", "basis", "calls")}
            pair[name]["errors"] = [e.get("error") for e in r["errors"]]
        rows.append(pair)

    def changed(r):
        return r["optimized"]["verdict"] != r["control"]["verdict"]

    valid = [
        r
        for r in rows
        if "ERROR" not in (r["optimized"]["verdict"], r["control"]["verdict"])
    ]
    summary = dict(
        optimized=stats(fast_rows, fast_end),
        control=stats(items, slow["wall_s"]),
        speedup=slow["wall_s"] / fast_end,
        elapsed_reduction=1 - fast_end / slow["wall_s"],
        changed=[r["id"] for r in rows if changed(r)],
        both_completed=len(valid),
        changed_when_both_completed=[r["id"] for r in valid if changed(r)],
        literature_changes_when_both_completed=[
            r["id"]
            for r in valid
            if r["optimized"]["literature"] != r["control"]["literature"]
        ],
    )
    save(dest / "paired.json", rows)
    save(dest / "summary.json", summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("control", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("log", type=Path)
    args = parser.parse_args()
    times = []
    for line in args.log.read_text().splitlines():
        fields = line.split()
        if len(fields) == 6 and fields[0].isdigit():
            times.append((int(fields[0]), float(fields[-1])))
            if fields[0] == "80":
                break
    build(args.control, args.output, times)
