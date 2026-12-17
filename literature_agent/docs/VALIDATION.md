# Software validation record

Recorded October 22, 2026 with version 0.3.0 and Python 3.12 in the project's `.venv`.

## Checks completed

- `pip install -e '.[all]'` succeeded and the CLI entry point worked.
- `python -m unittest discover -s tests -v` passed all 45 tests.
- Coverage included legacy behavior, schema and citation validation, chunk extraction and synthesis, source sentences and PDF page numbers, duplicate DOIs, model cache isolation, abstention on conflict, call budgets, error states, isolation of gold labels and inclusion of errors in evaluation denominators.
- Local HTTP stubs checked Ollama and Chat Completions request and response formats, authentication and usage reporting.
- A running REST server handled requests, authentication, invalid inputs and report retrieval.
- An official MCP client connected to a real stdio subprocess, completed the handshake, listed tools and called `verify_claim`.
- CLI dry runs, batch, evaluate, doctor and the legacy CLI succeeded.
- A two-page synthetic PDF tested extraction, page numbering, page limits and JSONL reimport.

## Standalone execution loop on October 22, 2026

Eleven additional tests covered follow-up searches after an empty first round, stopping when no new material appears, global query budgets, the single-round baseline, cross-round model budgets, visibility of later retrieval errors, persistent events and checkpoints with REST access, isolation of concurrent runs, preservation of source aliases, ignoring instructions in source text and retaining earlier counterexamples after reranking.

The MCP test also called `get_run_trace`. All 34 compatibility tests remained in the suite. The local log was `runs/test-results-v03.txt`.

The demo at `runs/loop-demo/latest.json` used a deterministic test model and synthetic corpus. Retrieval found nothing in round one and located material in round two. The run finished after two model interface calls. It tested execution only.

Planning used rule-based gap classification and English query expansion. This version omitted free-form LLM planning, automatic recovery and multi-agent collaboration. The core and REST service used the Python standard library. PDF and MCP support were optional. There were no Harness, Cordis or Node.js runtime dependencies.

## Public API connectivity on October 21, 2026

The previous version searched for `bearing vibration` with a limit of one result per source and no API keys.

| Source | Observed result |
|---|---|
| OpenAlex | One result, followed by a cache hit on the second request |
| arXiv | Connection failure or timeout |
| Semantic Scholar | HTTP 429 rate limit |

The local record at `runs/online-smoke/result.json` captures connectivity at test time only. If any enabled source fails, verification returns `partial_error / INCONCLUSIVE`. Enable only available sources when appropriate.

## Limits of this validation

- No live LLM calls or model charges occurred in these tests. Stubs and deterministic models verified software behavior only.
- These tests establish no accuracy on FailureSensorIQ, SciFact or other gold sets.
- The exercise included neither 50 human-labeled industrial relations nor domain-expert review.
- Tests covered full-text download safeguards. Publisher-specific PDF downloads and layouts still require compatibility checks.
- This version omitted OCR, automatic source authentication, certification of study independence, MATLAB execution and AssetOpsBench registration.

With real models and papers configured, review evidence quality on development data before running `evaluate` on a held-out set. Successful retrieval without usable text yields `no_evidence`, which can count as an INCONCLUSIVE abstention. Network, model and validation failures count separately as ERROR.
