"""Pump80 Verify with gap-driven search of pre-fetched candidate pools."""

import argparse
import asyncio
from copy import deepcopy
import json
import time
from collections import Counter
from .pump_batch import (
    DocumentFirst,
    digest,
    LiteratureAgent,
    Settings,
    ROOT,
    OUT,
    save,
    relations,
    judge,
    prefix_metrics,
    normalize_claim,
    plan_queries,
)
from .wide_index import AdaptiveIndex
from .wide_search import CLAIMS, read


class WideAgent(LiteratureAgent):
    def _verify_round(self, claim, *, run, docs, **kwargs):
        fresh = [d for d in docs if d["id"] not in getattr(run, "seen_articles", set())]
        report = super()._verify_round(
            claim,
            run=run,
            docs=fresh,
            prior_evidence=getattr(run, "cards", ()),
            **kwargs,
        )
        run.seen_articles = {d["id"] for d in docs}
        run.cards = report["evidence"]
        return report


class WideModel(DocumentFirst):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.identity = digest([self.identity, "single_sentence_cards_v1"])

    def generate(self, messages, schema):
        docs = json.loads(messages[-1]["content"])["documents"]
        constrained = deepcopy(schema)
        items = constrained["properties"]["evidence"]
        props = items["items"]["properties"]
        # Each extraction card contains exactly one quotation. Synthesis
        # renumbers each card locally, so every card has just sentence 0.
        if not docs or any(not d["sentences"] for d in docs):
            raise ValueError("Empty evidence source")
        if len(docs) > 1 and any(len(d["sentences"]) != 1 for d in docs):
            raise ValueError("Expected single-quotation cards")
        ids = [s["sentence_id"] for s in docs[0]["sentences"]]
        props["sentence_ids"] = {
            "type": "array",
            "minItems": 1,
            "maxItems": 1,
            "items": {"type": "integer", "enum": ids},
        }
        messages = deepcopy(messages)
        messages[0]["content"] = messages[0]["content"].replace(
            "Evidence may span multiple sentences.",
            "Use one sentence per item. Cite additional sentences separately. Be concise.",
        )
        items["maxItems"] = 3
        constrained["properties"]["limitations"]["maxItems"] = 3
        result = super().generate(messages, constrained)
        result.usage["wire_system"] = messages[0]["content"]
        return result


def config(directory, url):
    cfg = Settings.load(ROOT / "workflow/ollama.auto.json")
    cfg.data_dir = str(directory / "store")
    cfg.corpus_paths = []
    cfg.constrain_document_ids = True
    cfg.top_k = 5
    cfg.per_source_limit = 5
    cfg.max_queries = 1
    cfg.max_total_queries = 2
    cfg.max_search_rounds = 2
    cfg.max_model_calls = 12
    cfg.max_context_chars = 64000
    cfg.timeout = 360
    cfg.model_cache = True
    cfg.batch_workers = 4
    cfg.max_model_concurrency = 4
    cfg.max_search_concurrency = 4
    cfg.model_key_env = "PUMP_VLLM_KEY"
    cfg.model_backend = "openai_compatible"
    cfg.model_base_url = url
    cfg.model = "Qwen/Qwen2.5-7B-Instruct"
    cfg.ollama_think = None
    cfg.model_extra = {"temperature": 0, "max_tokens": 4096}
    cfg.validate()
    return cfg


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="wide_l4")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--probe", action="store_true")
    selection.add_argument("--ids", nargs="+", help="Run only these unique claim IDs")
    args = parser.parse_args()
    if not args.name.replace("_", "").isalnum():
        parser.error("Invalid output name")
    dest = OUT / args.name
    dest.mkdir(exist_ok=False, parents=True)
    tick = time.monotonic()
    all_claims = CLAIMS
    if len(all_claims) != 80:
        raise ValueError("Incorrect claim count")
    index = AdaptiveIndex(all_claims)
    initial = {
        c["question_id"]: index.search(plan_queries(normalize_claim(c), 1)[0], 5)
        for c in all_claims
    }
    if any(len(g) != 5 for g in initial.values()):
        raise ValueError("Insufficient first round")
    freq = Counter(d["id"] for docs in initial.values() for d in docs)
    ordered = sorted(
        all_claims,
        key=lambda c: min((-freq[d["id"]], d["id"]) for d in initial[c["question_id"]]),
    )
    if args.probe:
        ordered = [all_claims[i] for i in (0, 79)]
    if args.ids:
        requested = set(args.ids)
        ordered = [c for c in ordered if c["question_id"] in requested]
        if len(ordered) != len(args.ids):
            parser.error("Unknown or duplicate claim IDs")
    url = "http://127.0.0.1:8000/v1"
    cfg = config(dest, url)
    save(dest / "settings.json", vars(cfg))
    save(dest / "prefix_start.json", prefix_metrics(url))
    agent = WideAgent(cfg, model=WideModel(cfg), providers=[index])
    mcp = asyncio.run(relations(ordered))
    for c in ordered:
        r = mcp[c["question_id"]]
        if (r["fault"], r["sensor"], r["severity"], r["ambient_C"]) != (
            c["fault"],
            c["sensor"],
            3,
            25,
        ):
            raise ValueError("Scope changed")
    save(dest / "mcp.json", mcp)
    print("Ready", len(ordered), "relations", flush=True)
    rows = []
    for i in range(0, len(ordered), 4):
        group = ordered[i : i + 4]
        for c, r in zip(group, agent.batch(group), strict=True):
            q = c["question_id"]
            if r["input"] != normalize_claim(c):
                raise ValueError(q)
            save(dest / (q + ".json"), r)
            result = judge(c, r, mcp[q])
            rows.append(result)
            print(
                len(rows),
                q,
                result["verdict"],
                r["stop_reason"],
                len(r["retrieved_documents"]),
                result["calls"],
                round(time.monotonic() - tick, 2),
                flush=True,
            )
        save(dest / "results.json", dict(wall_s=time.monotonic() - tick, rows=rows))
    save(dest / "prefix_end.json", prefix_metrics(url))
    if args.probe:
        assert all(row["calls"] >= 5 and not row["errors"] for row in rows)
        assert (
            read(dest / "prefix_end.json")["vllm:prefix_cache_hits_total"]
            > read(dest / "prefix_start.json")["vllm:prefix_cache_hits_total"]
        )


if __name__ == "__main__":
    main()
