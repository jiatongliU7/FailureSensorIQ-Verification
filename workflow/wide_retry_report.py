"""Audit selective retries and preserve the original 80-row run."""

from collections import Counter
from .wide_compare import compare
from .wide_search import OUT, read, save


def summarize(rows):
    counts = Counter(r["verdict"] for r in rows)
    return dict(
        n=len(rows),
        counts=dict(counts),
        decisive=counts["SUPPORTED"] + counts["REFUTED"],
        matches=sum(r["verdict"] == r["reference"] for r in rows),
    )


def main():
    target = OUT / "retry16"
    output = target / "comparison"
    compare("retry16", output, partial=True)
    original = read(OUT / "wide_l4/results.json")["rows"]
    data = read(target / "results.json")
    retry = {r["question_id"]: r for r in data["rows"]}
    failed = {r["question_id"] for r in original if r["verdict"] == "ERROR"}
    if (len(original) != 80 or len({r["question_id"] for r in original}) != 80
            or len(data["rows"]) != 16 or set(retry) != failed):
        raise ValueError("Expected exactly the original failures")
    merged, changes = [], []
    for old in sorted(original, key=lambda r: r["question_id"]):
        q = old["question_id"]
        new = retry.get(q, old)
        if any(old[k] != new[k] for k in ("reference", "simulation")):
            raise ValueError(f"Changed reference or simulation for {q}")
        merged.append(new)
        changes.append(dict(
            id=q, rerun=q in retry, previous=old["verdict"],
            current=new["verdict"], literature=new["literature"],
            simulation=new["simulation"], reference=new["reference"],
            calls=new["calls"], basis=new["basis"],
        ))
    summary = dict(
        original=summarize(original), retry=summarize(data["rows"]),
        combined=summarize(merged), retry_seconds=data["wall_s"],
        retry_calls=sum(r["calls"] for r in data["rows"]),
    )
    save(output / "merged.json", changes)
    save(output / "recovery.json", summary)
    print(summary)


if __name__ == "__main__":
    main()
