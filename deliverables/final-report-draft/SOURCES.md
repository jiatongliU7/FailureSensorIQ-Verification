# Evidence and citation map

Date: 2026-12-17. References were checked against the following primary sources. Summaries in the manuscript are limited to the cited task/method descriptions; the bibliography does not imply a new literature-review experiment or a reproduction of these papers.

## External references

| Key | Primary source | Use |
|---|---|---|
| failuresensoriq | [Constantinides et al., FailureSensorIQ](https://arxiv.org/abs/2506.03278); repository also supplies its NeurIPS2025 citation | Industrial MCQA origin; not physical ground truth |
| scifact | [Wadden et al., EMNLP2020](https://aclanthology.org/2020.emnlp-main.609/) | Scientific evidence labels and rationales; authors, year, pages and DOI |
| rag | [Lewis et al., NeurIPS2020](https://arxiv.org/abs/2005.11401) | Retrieval-augmented generation; distinguish its dense retriever/training from this prototype |
| bm25 | [Robertson and Zaragoza, DOI10.1561/1500000019](https://doi.org/10.1561/1500000019) | BM25 lexical ranking; bibliography intentionally omits conflicting page/volume metadata shown by different publisher records |
| pagedattention | [Kwon et al., SOSP2023](https://arxiv.org/abs/2309.06180) | vLLM and KV-cache management |
| apc | [vLLM v0.31.0 documentation](https://docs.vllm.ai/en/v0.31.0/features/automatic_prefix_caching/) | Shared-prefix computation reuse and prefill/decoding distinction |
| qwen | [Yang et al., Qwen2.5 Technical Report](https://arxiv.org/abs/2412.15115) | Model family; experiment uses the pinned run configuration, not all paper benchmarks |

## Project facts and data

Paths below are relative to the HPML Final Project workspace.

- FINAL_REPORT_REQUIREMENTS.md: official six-page/IEEE/appendix/submission/AI requirements.
- FINAL_REPORT_OUTLINE.md: accepted chapter order and source mapping.
- context/final-report-outline-20261217/slides-outline-source.json: 23-slide snapshot, revision2H_A6USEt2vzYg.
- context/ppt-prepare-main-20261217/final-presentation.json: actual dashboard hyperlink.
- context/dual-mode-e2e-20261217/repo/ at base3129e04e2e80984041ec3ca86f0399db634c5db4: current team main; local physical-input changes are distinguished from this base.
- literature_agent/literature_agent/{agent,requirements,preparation,simulator,concurrency}.py and rules/: Verify/Prepare behavior, requirements, native adaptation and bounded workers.
- pump_mcp/data/relation_results.csv:80 pump pairs,36 source-related and44 source-unrelated; these are dataset labels.
- pump_simulator/README.md, pump_mcp/README.md and workflow/JUDGMENT.md: model/trust/lookup/judgment boundaries.
- deliverables/lit-prepare-live-20261217/{PROTOCOL.md,REPORT_ZH.md,QUALITY_NOTES.md,summary.csv}: H100 timing,192 attempts/576 requests,0ready,186invalid+6errors,repeatability audit. The copied CSV in this folder is byte-identical to summary.csv.
- context/dual-mode-e2e-20261217/E2E_RESULTS.json: final native experiment generated2026-12-18T01:02:48Z, four successful cases, strict blocking, registered fallback and inconclusive judgments. Its local schema4 pilot is separate from the H10027-field-era profile.
- context/dual-mode-e2e-20261217/CLEANUP.json: final resource cleanup; no cloud queries were made for drafting.
- context/final-report-outline-20261217/BENCHMARK-op05-source.md and op05-benchmark-source.json: fixed profile branchfaa1c11; live Verify + archived MCP timing, not a new native solve.
- Team code's simulation_optimization/results/summary.csv, literature_agent/hpml work/README.md, and surrogate/runs/v111_round2/SUMMARY.md: brief factual summaries in sections left for the corresponding authors.

No unpublished run was relabeled as a main-branch result, and no missing usage or missing physical field was filled with a fabricated value.



## 2026-12-18 scope update

The user cancelled the new native MATLAB runs. Their single-case model outputs and partial native records remain separately preserved in context/dual-mode-report-refresh-20261218 and are not presented here as a completed new paired experiment. The current task runs Verify and Prepare on the same sixteen relation tuples from the historical weak-model Prepare workload; Verify uses the matching original Pump80 claims. The manuscript reserves Section IV-F for later author insertion. New batch outcomes are to be reported separately under context/dual-mode-lit-batch-20261218, without filling those report placeholders. The earlier native pilot and historical H100 scaling measurements remain unchanged.


## Physical simulator explanation

Section III-C follows the project working specification PUMP_SIMULATOR_REQUIREMENTS.md/PDF (2026-10-30), especially Sections 3–5 and 7: drive/network feedback, geometry/contact fault injection, thermal/viscosity feedback, observation conversions and missing paths. This is a working design document, not a claim of completed ten-output coverage. Current implementation facts were checked against pump_simulator/README.md and src/{s3_config,vc_balance,vs_equilibrate,vs_formal,vs_case}.m in the frozen local source. The new physical-coupling diagram is generated by plot_pump_physics.py; it contains no experiment outcomes.
