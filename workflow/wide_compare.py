"""Audit actual extraction inputs and compare expanded retrieval with the original L4 run."""

import argparse
from collections import Counter
import json
from .wide_search import W, CLAIMS, OUT, read, save, digest
from .pump_batch import judge, normalize_claim


def compare(run, dest, partial=False):
    p = OUT / run
    old = OUT / "cloud_expanded"
    baseline = read(old / "results.json")
    prev = {x["question_id"]: x for x in baseline["rows"]}
    archive = read(old / "mcp.json")
    mcp = read(p / "mcp.json")
    data = read(p / "results.json")
    claims = {c["question_id"]: c for c in CLAIMS}
    result = []
    articles = set()
    source_counts = Counter()
    inferences = 0
    for row in data["rows"]:
        q = row["question_id"]
        raw = read(p / (q + ".json"))
        oldrow = prev[q]
        assert mcp[q] == archive[q] and row == judge(claims[q], raw, mcp[q])
        assert normalize_claim(claims[q]) == raw["input"]
        selection = read(W / "selected" / (q + ".json"))
        docs = {d["id"]: d for d in selection["first"] + selection["follow"]}
        chosen = raw["retrieved_documents"]
        assert 5 <= len(chosen) <= 10 and len({d["id"] for d in chosen}) == len(chosen)
        extracted = []
        bodies = []
        sources = Counter()
        for call in raw["model_calls"]:
            if not call.get("messages"):
                continue
            ms = call["messages"]
            fields = json.loads(ms[-1]["content"])
            supplied = fields.pop("documents")
            payload = json.dumps({"documents": supplied, **fields}, ensure_ascii=False)
            wire = [*ms[:-1], dict(ms[-1], content=payload)]
            usage = call.get("usage", {})
            actual = usage.get("original_usage", usage)
            if "wire_system" in actual:
                wire[0] = dict(wire[0], content=actual["wire_system"])
            assert digest(wire) == actual["wire_sha256"]
            inferences += 1
            if call["stage"] != "extract":
                continue
            for d in supplied:
                ident = d["doc_id"].rsplit("_chunk_", 1)[0]
                src = docs[ident]
                assert d["text_source"] == src["text_source"]
                assert [s["text"] for s in d["sentences"]] == src["sentences"]
                extracted.append(ident)
                sources[src["text_source"]] += 1
                articles.add(
                    (src.get("doi") or ident).lower().removeprefix("https://doi.org/")
                )
                if src["text_source"] in ("pdf_text", "xml_body"):
                    bodies.append(ident)
        assert len(set(extracted)) == len(extracted)
        source_counts.update(sources)
        result.append(
            dict(
                id=q,
                initial=selection["initial_count"],
                reserve=selection["reserve_count"],
                rounds=len(raw["rounds"]),
                stop=raw["stop_reason"],
                selected=len(chosen),
                verified_extractions=len(extracted),
                bodies=len(bodies),
                sources=dict(sources),
                prior=oldrow["verdict"],
                current=row["verdict"],
                prior_literature=oldrow["literature"],
                literature=row["literature"],
                simulation=row["simulation"],
                reference=row["reference"],
                calls=row["calls"],
                errors=[e["error"] for e in row["errors"]],
            )
        )
    n = len(result)
    if len({r["id"] for r in result}) != n or (not partial and n != 80):
        raise ValueError("Incomplete or duplicate records")
    valid = [r for r in result if "ERROR" not in (r["prior"], r["current"])]
    changed = [r for r in result if r["prior"] != r["current"]]
    stats = dict(
        n=n,
        seconds=data["wall_s"],
        previous_seconds=baseline["wall_s"],
        verified_responses=inferences,
        model_attempts=sum(r["calls"] for r in result),
        candidate_counts=dict(Counter(r["initial"] for r in result)),
        counts=dict(Counter(r["current"] for r in result)),
        stops=dict(Counter(r["stop"] for r in result)),
        sources=dict(source_counts),
        unique_articles=len(articles),
        claims_with_body=sum(bool(r["bodies"]) for r in result),
        followups=sum(r["rounds"] > 1 for r in result),
        selected=dict(Counter(r["selected"] for r in result)),
        matches=sum(r["current"] == r["reference"] for r in result),
        previous_matches=sum(r["prior"] == r["reference"] for r in result),
        both_completed=len(valid),
        changed=[r["id"] for r in changed],
        changed_valid=[r["id"] for r in valid if r["prior"] != r["current"]],
        lit_changes=[
            r["id"] for r in valid if r["prior_literature"] != r["literature"]
        ],
        improved=[r["id"] for r in changed if r["current"] == r["reference"]],
        regressed=[r["id"] for r in changed if r["prior"] == r["reference"]],
    )
    if (p / "prefix_end.json").exists():
        start = read(p / "prefix_start.json")
        stats["counters"] = {
            k: v - start[k] for k, v in read(p / "prefix_end.json").items()
        }
    dest.mkdir(exist_ok=True, parents=True)
    save(dest / "summary.json", stats)
    save(dest / "paired.json", sorted(result, key=lambda r: r["id"]))
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", default="wide_l4")
    parser.add_argument("--partial", action="store_true")
    args = parser.parse_args()
    compare(args.run, OUT / args.run / "comparison", args.partial)
