# Literature agent validation record

Recorded on 2026-10-22 with version 0.3.0 and Python 3.12 in a local virtual environment.

## Completed checks

- Installed the package with `pip install -e '.[all]'` and verified the CLI entry point.
- All 45 tests passed with `python -m unittest discover -s tests -v`.
- Coverage included compatibility, schema and citation checks, chunk extraction and synthesis, PDF page references, DOI deduplication, cache isolation, conflicts, budgets, error handling and isolation of gold labels.
- Local HTTP stubs checked Ollama and Chat Completions payloads, authentication and usage.
- REST tests started the service and checked authentication, invalid requests and report retrieval.
- An MCP stdio subprocess completed the official client handshake, listed tools and ran `verify_claim`.
- CLI checks covered dry runs, batch processing, evaluation, diagnostics and legacy commands.
- A two-page test PDF exercised extraction, page numbering, page limits and JSONL reimport.

## Execution loop checks on 2026-10-22

Eleven additional tests covered empty first rounds, exhausted results, query and model budgets, single-round baselines, later retrieval failures, persistent checkpoints and REST access, run isolation, source aliases, untrusted text and counterexamples after reranking.

The MCP suite also called `get_run_trace`. All 34 compatibility tests remained in place. The original local log was runs/test-results-v03.txt.

A deterministic model with a synthetic corpus found no results in round one and retrieved evidence in round two. The demo ended after two model calls and tested control flow only.

English rules classify evidence gaps and expand queries. The runtime uses Python without Harness, Cordis or Node.js. PDF and MCP support are optional. Automatic recovery and multi-agent planning were outside this release.

## Connectivity on 2026-10-21

The previous release queried `bearing vibration` without credentials and requested one record per provider.

| Provider | Observed result |
|---|---|
| OpenAlex | One result and a cache hit on repeat |
| arXiv | Connection failure or timeout |
| Semantic Scholar | HTTP 429 rate limit |

These historical results may change. A source failure produces `partial_error` and `INCONCLUSIVE`. Configure the sources available in your environment.

## Scope and limitations

- The software checks used HTTP stubs and deterministic models without paid inference.
- They establish no accuracy figure for FailureSensorIQ or SciFact.
- No expert-reviewed set of 50 industrial relations was supplied.
- Download safeguards were tested. Publisher layouts and compatibility vary.
- OCR, study authentication, independent replication checks, MATLAB execution and AssetOpsBench registration were outside the agent.

Review development evidence before evaluating a held-out set. Successful retrieval without usable text can produce `no_evidence` and an inconclusive verdict. Network, model and validation failures count as errors. See the [subsequent pilot](SCIFACT_PILOT.md).
