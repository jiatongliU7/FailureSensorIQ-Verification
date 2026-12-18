"""Pump80 Prepare path. Shares evidence, not votes, with Verify."""

from copy import deepcopy
import json
import time
from collections import Counter

from .pump_batch import (
    OUT,
    ROOT,
    DocumentFirst,
    LiteratureAgent,
    LocalSearch,
    Settings,
    key,
    original,
    save,
)


class ParameterModel(DocumentFirst):
    """Limit unsupported boilerplate and restrict IDs to the current request."""

    def generate(self, messages, schema):
        body = json.loads(messages[-1]["content"])
        constrained = deepcopy(schema)
        props = constrained["properties"]
        props["limitations"]["maxItems"] = 2
        params = props["parameters"]
        fields = [field["id"] for field in body["required_inputs"]]
        params["maxItems"] = min(4, len(fields))
        item = params["items"]["properties"]
        item["field_id"]["enum"] = fields
        item["doc_id"]["enum"] = [doc["doc_id"] for doc in body["documents"]]
        messages = deepcopy(messages)
        messages[0]["content"] += (
            " Return up to four clearly stated fields, each once. If there are none,"
            " return empty arrays. Give at most two brief limitations in total."
            " Do not list missing fields or use placeholder values."
        )
        return super().generate(messages, constrained)


def prepare(claims, directory, workers, *, expanded, live_config=None):
    from dataclasses import replace

    start = time.monotonic()
    docs = {d["id"]: d for pair in original().values() for d in pair}
    if expanded:
        for ident, d in list(docs.items()):
            item = json.loads((OUT / "papers" / (key(d) + ".json")).read_text())
            if item["result"] == "pdf":
                pdf = item["document"]
                docs[ident] = {**d, **pdf, "id": ident, "fulltext_url": pdf["url"]}
    cfg = replace(live_config) if live_config else Settings()
    cfg.data_dir = str(directory / "prepare-store")
    cfg.batch_workers = workers
    cfg.sources = ["local"]
    cfg.corpus_paths = []
    cfg.max_queries = 3
    cfg.max_total_queries = 3
    cfg.max_search_rounds = 1
    cfg.top_k = 2
    cfg.chunks_per_document = 1
    cfg.max_model_calls = 2
    agent = LiteratureAgent(
        cfg,
        providers=[LocalSearch(list(docs.values()))],
        model=ParameterModel(cfg) if live_config else None,
    )
    selected = json.loads(
        (ROOT / "literature_agent/examples/simulation.case-selection.json").read_text()
    )
    relations = [
        dict(
            asset="pump",
            fault=c["fault"],
            sensor=c["sensor"],
            question_id=c["question_id"],
        )
        for c in claims
    ]
    reports = agent.prepare_batch(
        relations, dry_run=not live_config, simulation_config=selected
    )
    summary = []
    for c, r in zip(claims, reports, strict=True):
        if r["input"]["question_id"] != c["question_id"]:
            raise ValueError("Prepare order mismatch")
        h = r["simulation_handoff"]
        summary.append(
            dict(
                id=c["question_id"],
                run_id=r["run_id"],
                status=r["status"],
                request_valid=h["request_valid"],
                ready=h["ready_to_simulate"],
                calls=r["metrics"]["model_calls"],
                queries=r["metrics"]["queries"],
                search_hits=r["metrics"]["search_cache_hits"],
                errors=r["errors"],
            )
        )
    report = dict(
        mode="live" if live_config else "retrieval_and_contract_only",
        workers=workers,
        seconds=time.monotonic() - start,
        rows=summary,
    )
    save(directory / "prepare.json", report)
    print(
        "Prepare",
        len(summary),
        Counter(r["status"] for r in summary),
        "valid",
        sum(r["request_valid"] for r in summary),
        "model calls",
        sum(r["calls"] for r in summary),
        "lookup hits",
        sum(r["search_hits"] for r in summary),
        flush=True,
    )
    return report


if __name__ == "__main__":
    from .pump_batch import prefix_metrics

    cfg = Settings.load(OUT / "cloud_expanded/settings.json")
    source = ROOT / "literature_agent/hpml work/pump80.jsonl"
    items = [
        json.loads(line) for line in source.read_text().splitlines() if line.strip()
    ]
    if len(items) != 80 or {c["question_id"] for c in items} != set(original()):
        raise ValueError("Invalid Prepare batch")
    dest = OUT / "cloud_prepare"
    dest.mkdir(exist_ok=False)
    save(dest / "prefix_start.json", prefix_metrics(cfg.model_base_url))
    prepare(items, dest, 8, expanded=True, live_config=cfg)
    save(dest / "prefix_end.json", prefix_metrics(cfg.model_base_url))
