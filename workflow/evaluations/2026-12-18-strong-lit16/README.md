# Strong-model Verify and Prepare: 16 matched relations

Status: Formal batch running; no numerical outcomes are claimed in this initial snapshot.
The formal manuscript reserves Section IV-F; new batch outcomes are reported separately here.

The tuples match PREP001--PREP016 from the H100 Qwen2.5-7B Prepare study, spanning eight faults and ten sensor types. Verify uses the matching original Pump80 claim texts and PA identifiers. Each mode runs once per tuple, giving 32 relation-level tasks. cases.json freezes both input forms without evaluation labels.

The client uses deepseek-ai/DeepSeek-V4-Pro-0813, temperature zero, thinking disabled, 8192 maximum completion tokens, no model-answer cache and no seeded answers. Native BM25 searches the historical 128-document real Prepare corpus. The current Prepare flow additionally uses its manufacturer catalogue and previously reviewed source charts. Global provider limits are two in-flight requests and five seconds between starts; bounded HTTP429 retries increase that interval. Provider prefix-cache usage is separate from answer reuse.

Prepare uses the current physical-input profile, explicit L3/OP05/25C/NOM/primary selections, protocol records, unresolved BOM/calibration records and strict evidence checks. It reports original provided/missing inputs without registered filling. No MATLAB, simulation lookup or registered fallback is part of this batch.

Code, profile, catalogue, retrieval and hardware differ from the weaker-model studies. Same relation tuples do not establish a controlled model-only ablation, independent scientific accuracy or strong scaling. Prepare counts have different requirement denominators. Weak Verify comparisons use the literature field, not simulation/joint verdicts. Dataset labels remain source assertions rather than independent physical ground truth.

The initial environment trial lacked FontTools for retained CFF PDF parsing. Its seven saved HTTP receipts, plus up to two interrupted in-flight requests of unknown usage, remain separate from formal statistics. The formal batch restarted clean with pypdf6.21.4, PyMuPDF1.26.7 and FontTools4.69.1; trial model answers were not reused.

source-manifest.json fingerprints the uncommitted experimental implementation; this results branch does not replace production source files. Raw paper text, model prompts, private run directories, cloud identifiers and credentials are excluded. Original reports and receipts are retained for audit.
