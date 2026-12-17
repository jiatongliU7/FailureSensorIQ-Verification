"""Audit the 80 input pairs, indexed selection, MCP scope and Prepare contracts without inference."""

import asyncio
import json
import tempfile
from pathlib import Path

from .prepare_pump import prepare
from .pump_batch import (
    MAP,
    OUT,
    ROOT,
    FrozenIndex,
    LiteratureAgent,
    Settings,
    original,
    relations,
    save,
)


def main():
    claims = [
        json.loads(line)
        for line in (ROOT / "literature_agent/hpml work/pump80.jsonl")
        .read_text()
        .splitlines()
    ]
    frozen = original()
    if len(frozen) != len(claims) or len(frozen) != 80:
        raise ValueError("Incorrect input count")
    data = asyncio.run(relations(claims))
    archive = ROOT / "local_runs/pump80_joint_20261216/mcp_relations.json"
    if archive.exists():
        old = json.loads(archive.read_text())
        for q, row in data.items():
            for field in (
                "fault",
                "sensor",
                "claim_id",
                "model_version",
                "simulation_conclusion",
                "severity",
                "ambient_C",
            ):
                if row[field] != old[q][field]:
                    raise ValueError((q, field))
    for c in claims:
        row = data[c["question_id"]]
        if (row["fault"], row["sensor"], row["severity"], row["ambient_C"]) != (
            c["fault"],
            c["sensor"],
            3,
            25,
        ) or row["simulation_conclusion"] not in MAP:
            raise ValueError(c)
    info = {}
    with tempfile.TemporaryDirectory() as base:
        for mode in ("abstract", "expanded"):
            directory = Path(base) / mode
            index = FrozenIndex(claims, frozen, mode == "expanded")
            cfg = Settings(
                data_dir=str(directory / "verify"),
                batch_workers=4,
                top_k=2,
                max_search_rounds=1,
                max_queries=1,
                max_total_queries=1,
            )
            reports = LiteratureAgent(cfg, providers=[index]).batch(
                claims, dry_run=True
            )
            count, with_pdf, unique = 0, 0, set()
            for claim, report in zip(claims, reports, strict=True):
                q = claim["question_id"]
                docs = report["retrieved_documents"]
                if (
                    report["errors"]
                    or q != report["input"]["question_id"]
                    or {d["id"] for d in docs} != {d["id"] for d in frozen[q]}
                ):
                    raise ValueError((q, report["errors"]))
                with_pdf += any(d["text_source"] == "pdf_text" for d in docs)
                for d in docs:
                    if d.get("synthetic_demo") or d.get("retracted"):
                        raise ValueError(q)
                    if d["text_source"] == "pdf_text":
                        count += 1
                        unique.add(d["id"])
                        original_pdf = index.papers[d["id"]]
                        for i, t, loc in zip(
                            d["selected_ids"],
                            d["sentences"],
                            d["locators"],
                            strict=True,
                        ):
                            if (
                                t != original_pdf["sentences"][i]
                                or loc != original_pdf["locators"][i]
                                or not loc["page"]
                            ):
                                raise ValueError(q)
            checks = prepare(claims, directory, 8, expanded=mode == "expanded")
            if not all(r["request_valid"] and not r["errors"] for r in checks["rows"]):
                raise ValueError("Prepare failed")
            info[mode] = dict(
                mcp=len(data),
                verify=len(reports),
                prepare=len(checks["rows"]),
                pdfs=len(unique),
                pdf_uses=count,
                claims_with_pdf=with_pdf,
            )
            print(mode, info[mode])
    save(OUT / "preflight.json", info)


if __name__ == "__main__":
    main()
