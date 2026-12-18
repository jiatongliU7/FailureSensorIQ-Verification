"""Recompute paired metrics using only the published, text-free records."""

import json
from collections import Counter
from pathlib import Path
from math import isclose

report = Path(__file__).resolve().parent
root = report.parents[2] / "local_runs" / "pump80-data" / report.name
if not root.is_dir():
    raise SystemExit("Download the data first. See workflow/evaluations/README.md.")


def load(file):
    return json.loads((root / file).read_text())


pairs = load("paired.json")
stats = load("summary.json")
full = {r["id"]: r for r in load("cloud_expanded.json")}
assert len(pairs) == len({r["id"] for r in pairs}) == len(full) == 80
assert {r["id"] for r in pairs} == set(full)
for r in pairs:
    row = full[r["id"]]
    assert len(r["evidence_sha256"]) == 64
    assert row["simulation"] == r["simulation"] and row["reference"] == r["reference"]
    assert all(
        row[k] == r["optimized"][k] for k in ("verdict", "literature", "basis", "calls")
    )
for arm in ("control", "optimized"):
    s = stats[arm]
    counts = Counter(r[arm]["verdict"] for r in pairs)
    assert counts == s["counts"] and sum(counts.values()) == s["n"]
    assert sum(r[arm]["calls"] for r in pairs) == s["calls"]
    assert counts["SUPPORTED"] + counts["REFUTED"] == s["decisive"]
    assert sum(r[arm]["verdict"] == r["reference"] for r in pairs) == s["matches"]
    assert isclose(s["agreement"], s["matches"] / 80)
    assert isclose(s["coverage"], s["decisive"] / 80)
    assert isclose(s["agreement_when_decided"], s["matches"] / s["decisive"])
valid = [
    r
    for r in pairs
    if "ERROR" not in (r["control"]["verdict"], r["optimized"]["verdict"])
]
assert len(valid) == stats["both_completed"]


def changes(rows, key):
    return [r["id"] for r in rows if r["control"][key] != r["optimized"][key]]


assert changes(pairs, "verdict") == stats["changed"]
assert changes(valid, "verdict") == stats["changed_when_both_completed"]
assert changes(valid, "literature") == stats["literature_changes_when_both_completed"]
ratio = stats["control"]["wall_s"] / stats["optimized"]["wall_s"]
assert isclose(ratio, stats["speedup"])
assert isclose(1 - 1 / ratio, stats["elapsed_reduction"])
print(f"Verified 80 pairs, {len(valid)} completed in both arms, {ratio:.3f}x speedup.")
