"""Compare completed runs with the conditional Pump80 evaluation, preserving errors."""

import argparse
import csv
import json
from collections import Counter
from .pump_batch import ROOT, OUT, save, judge, digest, original, key

BASELINE = ROOT / "local_runs/pump80-data/2026-12-16-pump80"


def read(f):
    return json.loads(f.read_text())


def audit_prompt(call, docs):
    messages = call["messages"]
    body = json.loads(messages[-1]["content"])
    sent_docs = body.pop("documents")
    payload = json.dumps({"documents": sent_docs, **body}, ensure_ascii=False)
    sent = [*messages[:-1], dict(messages[-1], content=payload)]
    if digest(sent) != call["usage"]["wire_sha256"]:
        raise ValueError("Wire prompt mismatch")
    pages = set()
    for doc in sent_docs:
        if call["stage"] != "extract" or doc["text_source"] != "pdf_text":
            continue
        source = docs[doc["doc_id"].rsplit("_chunk_", 1)[0]]
        pdf = read(OUT / "papers" / (key(source) + ".json"))["document"]
        for sentence in doc["sentences"]:
            i = sentence["sentence_id"]
            if "original_ids" in source:
                i = source["original_ids"][i]
            j = source["selected_ids"][i]
            if sentence["text"] != pdf["sentences"][j]:
                raise ValueError("PDF text mismatch")
            pages.add(pdf["locators"][j]["page"])
    return pages


def comparison(directory):
    if not BASELINE.is_dir():
        raise SystemExit("Install the baseline data as described in workflow/evaluations/README.md.")
    with (BASELINE / "workflow_results.csv").open(encoding="utf-8-sig") as f:
        old = {r["question_id"]: r for r in csv.DictReader(f)}
    prior = read(BASELINE / "workflow_summary.json")
    time0 = prior["batch_wall_s"]
    run = read(directory / "results.json")
    remote = read(directory / "mcp.json")
    if len(run["rows"]) != 80 or set(old) != {r["question_id"] for r in run["rows"]}:
        raise ValueError("Incomplete batch")
    changed = []
    uses = []
    unique = set()
    cases = set()
    ids = set()
    diff = []
    metrics = Counter()
    pairs = original()
    verified = 0
    later_pages = set()
    for row in sorted(run["rows"], key=lambda r: r["question_id"]):
        q = row["question_id"]
        previous = old[q]
        raw = read(directory / (q + ".json"))
        if raw["input"]["question_id"] != q or row != judge(
            raw["input"], raw, remote[q]
        ):
            raise ValueError(q)
        if (
            previous["reference_verdict"] != row["reference"]
            or previous["simulation_verdict"] != row["simulation"]
        ):
            raise ValueError("Changed labels or simulation " + q)
        ids.add(raw["run_id"])
        docs = {d["id"]: d for d in raw["retrieved_documents"]}
        if set(docs) != {d["id"] for d in pairs[q]}:
            raise ValueError("Paper substitution " + q)
        for c in raw["model_calls"]:
            usage = c.get("usage", {})
            for category in ("input_tokens", "output_tokens", "cached_tokens"):
                metrics[category] += usage.get(category) or 0
            if c.get("error"):
                continue
            if usage.get("wire_sha256"):
                pages = audit_prompt(c, docs)
                verified += 1
                if any(page > 1 for page in pages):
                    later_pages.add(q)
            if c["stage"] == "extract":
                for d in json.loads(c["messages"][-1]["content"])["documents"]:
                    if d["text_source"] == "pdf_text":
                        uses.append(d["doc_id"])
                        unique.add(d["doc_id"].rsplit("_chunk_", 1)[0])
                        cases.add(q)
        if previous["final_verdict"] != row["verdict"]:
            changed.append(q)
        diff.append(
            dict(
                id=q,
                claim=previous["claim"],
                prior=previous["final_verdict"],
                prior_literature=previous["literature_verdict"],
                changed=q in changed,
                matches=row["reference"] == row["verdict"],
                pdf_sent=q in cases,
                **row,
            )
        )
    if len(ids) != 80:
        raise ValueError("Duplicate agent runs")
    decisive = [r for r in diff if r["verdict"] in ("SUPPORTED", "REFUTED")]
    correct = sum(r["matches"] for r in diff)
    summary = dict(
        run=directory.name,
        model=read(directory / "settings.json")["model"],
        seconds=run["wall_s"],
        prior_seconds=time0,
        wall_ratio=time0 / run["wall_s"],
        counts=dict(Counter(r["verdict"] for r in diff)),
        prior_counts=prior["counts"],
        correct=correct,
        agreement=correct / 80,
        coverage=len(decisive) / 80,
        decisive_agreement=correct / len(decisive) if decisive else None,
        changed=changed,
        improved=[r["id"] for r in diff if r["changed"] and r["matches"]],
        regressed=[
            r["id"] for r in diff if r["changed"] and r["prior"] == r["reference"]
        ],
        verified_prompts=verified,
        claims_with_pages_after_first=len(later_pages),
        actual_pdf_claims=len(cases),
        actual_pdf_documents=len(unique),
        pdf_extractions=len(uses),
        model_attempts=sum(r["calls"] for r in diff),
        response_cache_hits=sum(r["cache_hits"] for r in diff),
        tokens=dict(metrics),
    )
    if (directory / "prefix_end.json").exists():
        start = read(directory / "prefix_start.json")
        summary["server_counters"] = {
            k: v - start[k] for k, v in read(directory / "prefix_end.json").items()
        }
    save(directory / "comparison.json", summary)
    save(directory / "per_claim.json", diff)
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run")
    comparison(OUT / parser.parse_args().run)
