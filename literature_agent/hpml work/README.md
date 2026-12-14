# Prefix KV cache experiment on NVIDIA L4

**Document-first prompting with prefix caching reduced mean time to first token by 70.3% and wall time per claim by 4.86%** compared with the same layout with caching disabled. Claim-first with caching had the lowest mean wall time. Document-first with caching completed the most claims per hour.

![Latency and throughput](KV-cache-L4.png)

[Download the figure as PDF](KV-cache-L4.pdf)

## Results

Qwen2.5-7B-Instruct on vLLM 0.31.0 processed [80 pump claims](pump80.jsonl) three times under each setting. All four groups used the same ordered claim and candidate document IDs. The 960 attempts included 5,760 model requests and took 17.28 hours excluding server startup.

| Prefix cache | Layout | Hit rate | TTFT (ms) | TPOT (ms) | Mean s/claim | P95 s | Completed/h | Errors / 240 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| OFF | [Claim first](metrics/off-claim_first/summary.json) | 0% | 972 | 60.36 | 63.72 | 82.70 | 46.61 | 42 |
| OFF | [Document first](metrics/off-document_first/summary.json) | 0% | 999 | 60.22 | 68.31 | 87.98 | 45.46 | 33 |
| ON | [Claim first](metrics/on-claim_first/summary.json) | 53.64% | 492 | 58.69 | 62.16 | 82.16 | 48.02 | 41 |
| ON | [Document first](metrics/on-document_first/summary.json) | 70.62% | 297 | 58.17 | 64.99 | 86.18 | 50.09 | 23 |

Hit rate is weighted by input tokens. TTFT and TPOT are request means based on streamed chunks. Mean time divides total group wall time by 240 attempts. P95 uses the pooled per-claim timings. GPU utilization averaged 99.66–99.73%, with peak memory of 21,144–21,348 MiB.

## Interpretation and limits

- The first group ran under driver 580.178.04. A driver update interrupted the experiment before the other three groups resumed. The document-first comparison avoids this change. Sequential run order and differing output lengths can also influence timing.
- The 821 completed attempts include 776 inconclusive and 45 supported decisions. The other 139 attempts failed validation. There were no refuted decisions. The pump inputs have no independent gold labels, so accuracy is unknown.
- Paired by claim and repetition, verdicts differed in 7 of 193 jointly completed claim-first pairs and 0 of 206 document-first pairs. Repeated trials share the same 80 claims.
- The most frequent validation messages concerned unsupported magnitude strings and missing matching references, with 163 occurrences each. One failed attempt can have several messages.

## Reproduce the analysis

Run the following in this folder with Python 3 and Matplotlib installed.

```bash
python analyze_l4.py
```

The script reads the bundled [metrics](metrics/), prints the results and regenerates both figures. Each group includes a manifest, three per-pass JSONL files, a summary and validation errors keyed by run ID. Adjacent CSV files contain GPU samples. The initial group comes from gpu-pump-294xeyj_ and the remaining groups from gpu-pump-gi4ay7o2. Pilot runs, startup failures, private logs, raw prompts and full model transcripts are excluded.
