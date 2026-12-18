"""Re-run Pump80 with frozen candidates, indexed passages, bounded workers and document-first prompts."""

import argparse
import asyncio
import hashlib
import json
import sys
import time
from collections import Counter
from urllib.parse import urlsplit
from urllib.request import urlopen


from .acquire_pump import BASE, OUT, ROOT, key, original
from .auto import ensure_model
from .judge import combine, literature_result

# Import after the source checkout bootstrap.
from literature_agent.agent import LiteratureAgent, normalize_claim, plan_queries
from literature_agent.config import Settings
from literature_agent.core import digest, retrieve
from literature_agent.documents import chunks
from literature_agent.index import LocalSearch
from literature_agent.models import HTTPModel


def save(p, d):
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1))
    tmp.replace(p)


class DocumentFirst(HTTPModel):
    """Use the same schema and content while sharing the document prefix across claims."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.identity = digest([self.identity, "document_first_v1"])

    def generate(self, messages, schema):
        # Keep the caller's original messages in the generic agent. The wrapper
        # logs the actual transmitted layout in usage for replay.
        body = json.loads(messages[-1]["content"])
        doc = body.pop("documents")
        payload = {"documents": doc, **body}
        sent = [
            *messages[:-1],
            dict(messages[-1], content=json.dumps(payload, ensure_ascii=False)),
        ]
        result = super().generate(sent, schema)
        result.usage.update(layout="document_first", wire_sha256=digest(sent))
        return result


class Scan:
    """Recompute BM25 on every request without postings or query memoization."""

    def __init__(self, docs):
        self.docs = docs

    def search(self, query, limit):
        return retrieve(query, self.docs, limit)


class FrozenIndex:
    name = "local"

    def __init__(self, claims, pairs, expanded, *, indexed=True):
        provider = LocalSearch if indexed else Scan
        self.lookup = {}
        self.papers = {}
        self.index = {}
        for c in claims:
            query = plan_queries(normalize_claim(c), 1)[0]
            docs = pairs[c["question_id"]]
            self.lookup[query] = provider(docs)
            for doc in docs:
                path = OUT / "papers" / (key(doc) + ".json")
                if not expanded or not path.exists() or doc["id"] in self.index:
                    continue
                info = json.loads(path.read_text())
                if info["result"] != "pdf":
                    continue
                pdf = info["document"]
                self.papers[doc["id"]] = pdf
                self.index[doc["id"]] = provider(chunks(pdf, 2000))
        if len(self.lookup) != len(claims):
            raise ValueError("Query collision")

    def search(self, query, limit):
        docs = self.lookup[query].search(query, limit)
        if len(docs) != 2:
            raise ValueError("Frozen pair lost")
        for doc in docs:
            ident = doc["id"]
            if ident not in self.index:
                continue
            pdf = self.papers[ident]
            candidates = self.index[ident].search(query, 8)
            ids = set()
            for chunk in candidates:
                if (
                    sum(len(pdf["sentences"][i]) for i in ids)
                    + sum(map(len, chunk["sentences"]))
                    <= 6500
                ):
                    ids.update(chunk["original_ids"])
            if not ids:
                continue
            seq = sorted(ids)
            doc.update(
                sentences=[pdf["sentences"][i] for i in seq],
                locators=[pdf["locators"][i] for i in seq],
                text_source="pdf_text",
                fulltext_url=pdf["url"],
                extraction_truncated=pdf["extraction_truncated"],
                pdf_sentence_count=len(pdf["sentences"]),
                selected_ids=seq,
            )
            doc["content_sha256"] = digest(doc["sentences"])
        return docs


async def relations(claims):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(
        command=sys.executable, args=["-B", "-m", "pump_mcp.server"], cwd=str(ROOT)
    )
    data = {}
    async with stdio_client(params) as streams, ClientSession(*streams) as server:
        await server.initialize()
        for c in claims:
            reply = await server.call_tool(
                "get_relation_verdict", dict(fault=c["fault"], sensor=c["sensor"])
            )
            row = reply.structuredContent
            if reply.isError or row["claim_id"] != c["question_id"]:
                raise RuntimeError("MCP mismatch")
            data[row["claim_id"]] = row
    return data


MAP = {
    "CONDITIONAL_SUPPORT": "SUPPORTED",
    "CONDITIONAL_COUNTEREVIDENCE": "REFUTED",
    "INCONCLUSIVE": "INCONCLUSIVE",
}


def judge(c, r, rel):
    simulation = {"verdict": MAP[rel["simulation_conclusion"]]}
    claim = {
        "literature_input": normalize_claim(c),
        "applicable_evidence_ids": [
            e["evidence_id"]
            for e in r["evidence"]
            if e["stance"] in ("SUPPORTS", "CONTRADICTS") and not e["synthetic_demo"]
        ],
    }
    lit = literature_result(claim, r)
    valid = (
        r["status"] == "completed"
        and not r["errors"]
        and not r["demo_only"]
        and r["input"] == claim["literature_input"]
    )
    result = (
        combine(lit, simulation)
        if valid
        else dict(verdict="ERROR", basis="execution_failed")
    )
    return dict(
        question_id=c["question_id"],
        literature=lit["verdict"],
        simulation=simulation["verdict"],
        **result,
        reference="SUPPORTED" if rel["dataset_label_en"] == "related" else "REFUTED",
        calls=len(r["model_calls"]),
        cache_hits=r["metrics"]["model_cache_hits"],
        pdfs=sum(x["text_source"] == "pdf_text" for x in r["retrieved_documents"]),
        errors=r["errors"],
    )


def prefix_metrics(endpoint):
    parts = urlsplit(endpoint)
    if (
        parts.hostname not in ("localhost", "127.0.0.1", "::1")
        or parts.scheme != "http"
        or parts.path.rstrip("/") != "/v1"
        or parts.username
        or parts.query
        or parts.fragment
    ):
        raise ValueError("Use local vLLM or an SSH tunnel to localhost /v1")
    with urlopen(f"http://{parts.netloc}/metrics", timeout=10) as response:
        lines = response.read().decode().splitlines()
    result = Counter()
    for line in lines:
        name = line.split("{")[0].split(" ")[0]
        if name in ("vllm:prefix_cache_queries_total", "vllm:prefix_cache_hits_total"):
            result[name] += float(line.split()[-1])
    if len(result) != 2:
        raise RuntimeError("vLLM prefix counters unavailable")
    return dict(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["abstract", "expanded"])
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--vllm", help="OpenAI-compatible /v1 base URL")
    parser.add_argument("--model", default="Qwen/Qwen2.5-7B-Instruct")
    parser.add_argument("--name")
    parser.add_argument("--prepare", choices=["check", "live", "skip"], default="check")
    parser.add_argument(
        "--control",
        action="store_true",
        help="Serial full-scan Verify with a dedicated uncached vLLM server",
    )
    parser.add_argument(
        "--resume-control",
        action="store_true",
        help="Resume the serial expanded run from a verified checkpoint",
    )
    args = parser.parse_args()
    if args.resume_control and (not args.control or args.mode != "expanded"):
        parser.error("Only the serial expanded control can be resumed")
    if args.control and (not args.vllm or args.workers != 1 or args.prepare != "skip"):
        parser.error("Control requires --vllm, --workers 1 and --prepare skip")
    if args.name and not args.name.replace("_", "").replace("-", "").isalnum():
        parser.error("Use a simple run name")
    directory = OUT / (args.name or args.mode)
    if args.resume_control:
        checkpoint = json.loads((directory / "results.json").read_text())
        if not 0 < len(checkpoint["rows"]) < 80:
            raise ValueError("Expected a partial batch")
    else:
        directory.mkdir(exist_ok=False, parents=True)
    tick = time.monotonic()
    source = ROOT / "literature_agent/hpml work/pump80.jsonl"
    if (
        hashlib.sha256(source.read_bytes()).hexdigest()
        != json.loads((BASE / "manifest.json").read_text())["input_sha256"]
    ):
        raise ValueError("Pump80 changed")
    claims = [json.loads(x) for x in source.read_text().splitlines() if x.strip()]
    pairs = original()
    if len(claims) != 80 or len(pairs) != 80:
        raise ValueError("Expected 80 relations")
    freq = Counter(d["id"] for docs in pairs.values() for d in docs)
    claims.sort(
        key=lambda c: min((-freq[d["id"]], d["id"]) for d in pairs[c["question_id"]])
    )
    index = FrozenIndex(
        claims, pairs, args.mode == "expanded", indexed=not args.control
    )
    for c in claims:
        if {
            d["id"] for d in index.search(plan_queries(normalize_claim(c), 1)[0], 2)
        } != {d["id"] for d in pairs[c["question_id"]]}:
            raise ValueError("Pair mismatch")
    cfg = Settings.load(ROOT / "workflow/ollama.auto.json")
    cfg.data_dir = str(directory / "store")
    cfg.corpus_paths = []
    cfg.constrain_document_ids = True
    cfg.top_k = 2
    cfg.max_model_calls = 3
    cfg.model_cache = not args.control
    if args.control:
        cfg.local_cache_size = 0
        cfg.workers = 1
    cfg.batch_workers = args.workers
    cfg.max_model_concurrency = 1
    cfg.max_search_concurrency = args.workers
    if args.vllm:
        counters = prefix_metrics(args.vllm)
        if args.control and counters["vllm:prefix_cache_hits_total"]:
            raise ValueError("Use a dedicated server without prefix caching")
        if not args.resume_control:
            save(directory / "prefix_start.json", counters)
        cfg.model_key_env = "PUMP_VLLM_KEY"
        cfg.model_backend = "openai_compatible"
        cfg.model_base_url = args.vllm
        cfg.model = args.model
        cfg.ollama_think = None
        cfg.model_extra = {"temperature": 0, "max_tokens": 4096}
        cfg.max_model_concurrency = args.workers
    else:
        ensure_model(cfg)
    cfg.validate()
    if args.resume_control:
        if vars(cfg) != json.loads((directory / "settings.json").read_text()):
            raise ValueError("Changed server or inference settings")
    else:
        save(directory / "settings.json", vars(cfg))
    agent = LiteratureAgent(cfg, model=DocumentFirst(cfg), providers=[index])
    if args.control:
        from contextlib import contextmanager
        import sqlite3

        @contextmanager
        def fresh_connection():
            db = sqlite3.connect(agent.store.path, timeout=30)
            try:
                with db:
                    yield db
            finally:
                db.close()

        agent.store.connect = fresh_connection
    data = asyncio.run(relations(claims))
    if args.resume_control:
        if data != json.loads((directory / "mcp.json").read_text()):
            raise ValueError("Changed simulation archive")
    else:
        save(directory / "mcp.json", data)
    print(
        "Ready",
        len(data),
        "MCP relations,",
        len(index.index),
        "PDF indexes",
        flush=True,
    )
    rows = []
    if args.resume_control:
        rows = checkpoint["rows"]
        for c, row in zip(claims[: len(rows)], rows, strict=True):
            q = c["question_id"]
            raw = json.loads((directory / (q + ".json")).read_text())
            if row != judge(c, raw, data[q]):
                raise ValueError("Invalid checkpoint for " + q)
        save(
            directory / "resume.json",
            dict(completed=len(rows), prior_s=checkpoint["wall_s"]),
        )
        tick -= checkpoint["wall_s"]
    for offset in range(len(rows), len(claims), args.workers):
        group = claims[offset : offset + args.workers]
        reports = [agent.verify(group[0])] if args.control else agent.batch(group)
        for c, r in zip(group, reports, strict=True):
            q = c["question_id"]
            save(directory / (q + ".json"), r)
            row = judge(c, r, data[q])
            rows.append(row)
            print(
                len(rows),
                q,
                row["verdict"],
                row["calls"],
                row["pdfs"],
                round(time.monotonic() - tick, 1),
                flush=True,
            )
        save(
            directory / "results.json", dict(wall_s=time.monotonic() - tick, rows=rows)
        )
    if args.vllm:
        end = prefix_metrics(args.vllm)
        save(directory / "prefix_end.json", end)
        if args.control and end["vllm:prefix_cache_hits_total"] != 0:
            raise RuntimeError("Control received prefix hits")
    if args.prepare != "skip":
        from .prepare_pump import prepare

        prepare(
            claims,
            directory,
            args.workers,
            expanded=args.mode == "expanded",
            live_config=cfg if args.prepare == "live" else None,
        )


if __name__ == "__main__":
    main()
