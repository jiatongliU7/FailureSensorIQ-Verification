# HPML final report — partial draft

Prepared 2026-12-17. This folder is a reviewable English manuscript draft, not a final submission.

## Completed sections

- I. Introduction
- II. Related Work
- III-A. Task Scope and System Architecture
- III-B. Verification, Preparation, and Simulation Contracts
- IV-C. Strong Scaling of Simulation Input Preparation

The user's “V-C” was interpreted as IV-C in the agreed outline. The other sections contain only short factual summaries and visible red TODOs. Profiling interpretation, performance reasoning, discussion, and conclusions remain for the experiment authors to write or review under the course's AI policy.

## Files

- report.tex: editable IEEE conference LaTeX.
- report.pdf: compiled reading copy, after visual verification.
- figures/prepare-batch-time.pdf: paper-size vector chart regenerated from the unchanged source CSV; the existing two-panel figure is retained separately as prepare-real-scaling.pdf.
- plot_prepare.py: chart generation script (Matplotlib3.11.2).
- data/prepare-summary.csv: unchanged existing source summary.
- SOURCES.md: citation and project-evidence map.
- validation.json: the final build and structure-check receipt.

Upload report.tex and the figures/ directory to Overleaf using the IEEE conference template. To regenerate the chart locally, install Matplotlib3.11.2 and run python plot_prepare.py. The references are embedded in report.tex; no separate BibTeX file is needed. The build uses the standard IEEEtran class, T1 font encoding, and xurl for long-link wrapping, without changing margins or default body font sizes. The bundled local Tectonic build writes intermediate files under build/.

## Review before submission

1. Confirm the course Team ID, author metadata, and public GitHub/dashboard access. The dashboard URL was recovered from the actual slide hyperlink, not guessed; public access was not confirmed by the web retrieval tool.
2. Each author fills their remaining TODOs, checks their results and wording, and supplies their own required analyses.
3. Keep the H100 workload distinct from the new physical-parameter pilot. Its 5.44x measures attempts; 0/192 attempts were evidence-ready, and all stopped after the first search round.
4. The physical-parameter pilot has now completed: both fresh healthy/fault pairs passed numerical gates, while strict Prepare still lacked 206 fields and the explicit fallback used no literature inputs. These local changes remain uncommitted/unpushed and are not the main-branch scaling configuration.
5. Complete the AI disclosure truthfully, identically in the README and report appendix. This manuscript text, reference checking, and compilation were prepared with AI assistance. The course rules on profiling/performance reasoning and written analysis remain applicable.
6. Replace the draft filename with Team<ID>_HPML_Final_Report.pdf only when the team has finalized its actual ID and document. Recheck the six-page main-content limit after the remaining sections are expanded.

This task did not edit the live slides, an Overleaf project, the implementation, repository visibility, or course submissions.



## 2026-12-18 scope update

The user cancelled the new native MATLAB runs. Their single-case model outputs and partial native records remain separately preserved in context/dual-mode-report-refresh-20261218 and are not presented here as a completed new paired experiment. The current task runs Verify and Prepare on the same sixteen relation tuples from the historical weak-model Prepare workload; Verify uses the matching original Pump80 claims. The manuscript reserves Section IV-F for later author insertion. New batch outcomes are to be reported separately under context/dual-mode-lit-batch-20261218, without filling those report placeholders. The earlier native pilot and historical H100 scaling measurements remain unchanged.
