"""Compare paired benchmark JSON files and stop on any output mismatch."""

import json
from pathlib import Path
from statistics import median
import sys


def compare(before, after):
    for key in ("os", "python", "corpus_sha256"):
        if before[key] != after[key]:
            raise ValueError(f"Incompatible {key}")
    groups = {}
    for a, b in zip(before["runs"], after["runs"], strict=True):
        for key in (
            "trial",
            "task",
            "phase",
            "n",
            "queries",
            "found",
            "expected",
            "signature",
        ):
            if a[key] != b[key]:
                raise ValueError(
                    f"Mismatch in {key}: {a['task']} {a['phase']} trial {a['trial']}"
                )
        groups.setdefault((a["task"], a["phase"]), []).append((a, b))
    if not groups:
        raise ValueError("No runs")
    for (task, phase), pairs in groups.items():

        def med(key):
            return [median(r[key] for r in records) for records in zip(*pairs)]

        old, new = med("wall_s")
        print(
            f"{task} {phase} ({len(pairs)} pairs): {old:.4f}s -> {new:.4f}s ({old / new:.2f}x)"
        )
        if phase == "first":
            a, b = [
                median(r["wall_s"] + r["setup_s"] for r in rows) for rows in zip(*pairs)
            ]
            print(f"  including setup: {a:.4f}s -> {b:.4f}s ({a / b:.2f}x)")
        print("  p95 ms: %.2f -> %.2f" % tuple(med("p95_ms")))
        print("  requests/s: %.2f -> %.2f" % tuple(med("throughput")))
    print("All paired signatures match.")


if __name__ == "__main__":
    compare(*(json.loads(Path(p).read_text(encoding="utf8")) for p in sys.argv[1:]))
