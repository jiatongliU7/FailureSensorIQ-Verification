"""Run from literature_agent/. The optional package path selects a baseline checkout."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import statistics
import sys
import tempfile
import time


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def sample(report):
    if report["errors"] or report["model_calls"]:
        raise RuntimeError("dry run failed")
    handoff = json.loads(json.dumps(report["simulation_handoff"]))
    for k in ["simulator_input", "request_template"]:
        if handoff.get(k):
            handoff[k].pop("run_id", None)
    return digest(
        [
            report["status"],
            report["stop_reason"],
            report.get("verdict"),
            report["queries"],
            report["retrieved_documents"],
            report.get("requirements"),
            handoff,
        ]
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--package", type=Path, default=Path.cwd())
    parser.add_argument("--trials", type=int, default=3)
    args = parser.parse_args()
    if os.getenv("PYTHONHASHSEED") != "0":
        parser.error("Set PYTHONHASHSEED=0 for both processes")
    sys.path.insert(0, str(args.package.resolve()))
    from literature_agent.agent import LiteratureAgent
    from literature_agent.config import Settings
    from literature_agent.requirements import RequirementRegistry

    src = Path(__file__).resolve().parents[1]
    pilot = src / "experiments/scifact_pilot_2026-10-29/retrieval_only"
    cases = [
        json.loads(s)
        for s in (pilot / "cases.jsonl").read_text(encoding="utf8").splitlines()
    ]
    sha = hashlib.sha256(args.corpus.read_bytes()).hexdigest()
    if (
        sha
        != json.loads((pilot / "manifest.json").read_text())["sha256"]["corpus.jsonl"]
    ):
        raise ValueError("SciFact corpus hash mismatch")
    rules = RequirementRegistry().rules
    grid = [
        dict(asset="pump", fault=f, sensor=s)
        for f in rules["faults"]
        for s in rules["sensors"]
    ]
    selection = dict(
        severity=3, op=5, ambient_C=25, scenario_id="NOM", variant="primary"
    )
    result = dict(
        python=platform.python_version(),
        os=platform.system(),
        corpus_sha256=sha,
        runs=[],
    )
    clock = time.perf_counter
    for trial in range(args.trials):
        for task, values, path in [
            ("verify", cases, args.corpus),
            ("prepare", grid, src / "examples/demo_corpus.jsonl"),
        ]:
            with tempfile.TemporaryDirectory() as folder:
                t = clock()
                agent = LiteratureAgent(
                    Settings(data_dir=folder, corpus_paths=[str(path.resolve())])
                )
                setup = clock() - t
                for phase in ["first", "repeat"]:
                    latencies = []
                    signatures = []
                    found = expected = hits = queries = 0
                    start_cpu = time.process_time()
                    for value in values:
                        t = clock()
                        if task == "verify":
                            report = agent.verify(value["input"], dry_run=True)
                        else:
                            report = agent.prepare_simulation(
                                value, dry_run=True, simulation_config=selection
                            )
                        latencies.append(clock() - t)
                        signatures.append(sample(report))
                        if task == "verify":
                            gold = set(value["gold_documents"])
                            expected += len(gold)
                            found += len(
                                gold.intersection(
                                    d["id"] for d in report["retrieved_documents"]
                                )
                            )
                        hits += sum(
                            bool(e.get("cached")) for e in report["search_trace"]
                        )
                        queries += len(report["search_trace"])
                    cpu = time.process_time() - start_cpu
                    wall = sum(latencies)
                    row = dict(
                        trial=trial,
                        task=task,
                        phase=phase,
                        n=len(values),
                        setup_s=setup if phase == "first" else 0,
                        wall_s=wall,
                        cpu_s=cpu,
                        p50_ms=statistics.median(latencies) * 1000,
                        p95_ms=sorted(latencies)[math.ceil(0.95 * len(values)) - 1]
                        * 1000,
                        throughput=len(values) / wall,
                        queries=queries,
                        hits=hits,
                        found=found,
                        expected=expected,
                        signature=digest(signatures),
                    )
                    result["runs"].append(row)
                    args.out.write_text(
                        json.dumps(result, indent=2) + "\n", encoding="utf8"
                    )
                    print(
                        trial,
                        task,
                        phase,
                        round(wall, 3),
                        hits,
                        queries,
                        found,
                        expected,
                        flush=True,
                    )


if __name__ == "__main__":
    main()
