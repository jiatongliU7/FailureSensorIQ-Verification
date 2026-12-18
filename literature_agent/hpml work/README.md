# Prefix KV cache experiment on NVIDIA L4

**Document-first prompting with prefix caching reduced mean time to first token by 70.3% and wall time per claim by 4.86%** compared with the same layout with caching disabled. Claim-first with caching had the lowest mean wall time. Document-first with caching completed the most claims per hour.

![Latency and throughput](KV-cache-L4.png)

[Download the figure as PDF](KV-cache-L4.pdf)

## Experiment environment and timing

| Parameter | L4 benchmark configuration |
|---|---|
| Hardware and precision | 1 × NVIDIA L4, BF16 model weights and compute, no quantization, KV cache dtype `auto` |
| Model | `Qwen/Qwen2.5-7B-Instruct`, revision `main` (no immutable revision recorded) |
| Serving stack | Python 3.10, vLLM 0.31.0 OpenAI-compatible server, PyTorch 2.13.0+cu132, Triton 3.7.1 |
| CUDA | Both drivers reported CUDA 13.0 in `nvidia-smi`. PyTorch was built for CUDA 13.2 and the installed `nvidia-cuda-runtime` package was 13.2.75. The local `nvcc` version was not recorded. |
| NVIDIA driver | 580.178.04 for cache OFF / claim first, then **580.196.07** for the remaining three settings |
| Engine | `max_model_len=32768`, `gpu_memory_utilization=0.92`, TP/PP/DP each 1, chunked prefill enabled |
| Server batching | Continuous batching. Inferred scheduler limits of `max_num_seqs=256` and `max_num_batched_tokens=2048` per scheduling step |
| Client workload | One claim at a time. Five extraction requests with up to four in flight, followed by one synthesis request |
| Generation | Temperature 0, `max_tokens=4096`, streamed responses with JSON schema constraints |

**Batching.** The launch script left both scheduler limits unset. The values above follow the [vLLM 0.31.0 OpenAI server defaults for this GPU](https://github.com/vllm-project/vllm/blob/v0.31.0/vllm/engine/arg_utils.py#L2858-L2887). Actual batch sizes varied with demand and were not recorded. The [client manifest](metrics/off-claim_first/manifest.json) records the four extraction workers.

**Warm-up.** Each setting started a fresh server. vLLM profiled the model, allocated the KV cache and warmed up the model before the client passed the server health check. Those three initialization steps took 29.02–29.49 seconds combined and were excluded from timing. The benchmark sent no separate warm-up requests. It timed all three passes of 80 claims, including the first request, and reused the same server across passes. With prefix caching enabled, later passes could reuse prefixes from earlier passes.

## Results

Qwen2.5-7B-Instruct on vLLM 0.31.0 processed [80 pump claims](pump80.jsonl) three times under each setting. All four groups used the same ordered claim and candidate document IDs. The 960 attempts included 5,760 model requests and took 17.28 hours excluding server startup.

| Prefix cache | Layout | Hit rate | TTFT (ms) | TPOT (ms) | Mean s/claim | P95 s | Completed/h | Errors / 240 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| OFF | [Claim first](metrics/off-claim_first/summary.json) | 0% | 972 | 60.36 | 63.72 | 82.70 | 46.61 | 42 |
| OFF | [Document first](metrics/off-document_first/summary.json) | 0% | 999 | 60.22 | 68.31 | 87.98 | 45.46 | 33 |
| ON | [Claim first](metrics/on-claim_first/summary.json) | 53.64% | 492 | 58.69 | 62.16 | 82.16 | 48.02 | 41 |
| ON | [Document first](metrics/on-document_first/summary.json) | 70.62% | 297 | 58.17 | 64.99 | 86.18 | 50.09 | 23 |

Hit rate is weighted by input tokens. TTFT and TPOT are request means based on streamed chunks. Mean time divides total group wall time by 240 attempts. P95 uses the pooled per-claim timings. GPU utilization averaged 99.66–99.73%, with peak memory of 21,144–21,348 MiB.

See the [OP05 GPU traces and end-to-end comparison](../../workflow/BENCHMARK.md) for separate experiments on a single question.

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
