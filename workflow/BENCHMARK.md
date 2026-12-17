# OP05 latency and prefix caching

## Live end-to-end comparison

**Mean latency fell from 15.955 s to 14.443 s (9.48%, 1.105×).**
All four pairs were faster with prompt caching, by 0.40–2.26 s.
See the [eight measured trials](op05_benchmark.json).

| Mean per question | OFF | ON |
|---|---:|---:|
| Literature including retrieval | 13.533 s | 11.812 s |
| Live model calls within literature | 13.526 s | 11.803 s |
| MCP session and two lookups | 2.419 s | 2.628 s |
| Joint decision computation | 0.120 ms | 0.147 ms |
| Total including orchestration and I/O | 15.955 s | 14.443 s |

The two model calls saved 1.72 s on average. MCP took 0.21 s longer in
the ON runs. With four pairs this difference may reflect session startup
variability. Each ON request reused 579 tokens, or 1,158 of 1,374 total
input tokens per question. OFF reused zero. The prompts and raw model
outputs matched across all eight runs, with 249 and 238 generated tokens.

Every run returned INCONCLUSIVE (insufficient evidence). The excerpt
did not establish the direction at OP05. The archived change was below
threshold. This is a completed workflow with an inconclusive decision.

The timer starts before reading the OP05 claim and covers preflight, retrieval,
live extraction and synthesis, model-only evidence selection, a new stdio MCP
session with healthy and L1 unbalance lookups, joint judgment and report writes.
It excludes model startup, Python startup and the final summary write.
The simulation branch uses the existing archive in lookup-only mode.
No MATLAB run or human review is included. This measures the effect of prompt
caching with both branches present. It cannot measure the combined speedup of
all project optimizations or the savings from replacing MATLAB with MCP.

The local run used Apple M5, Python 3.12, llama.cpp b13404 and
[Qwen3-4B Q4_K_M](https://huggingface.co/Qwen/Qwen3-4B-GGUF).
Both servers used one slot and identical generation settings. The workflow
uses one bundled source excerpt and two live requests per trial. Answer caching
is disabled. Both arms restrict generated citation IDs to the documents in each
request after a pilot miscopied an ID. The normal evidence checks still run.
The pilot and one warm-up per arm are excluded. Four pairs alternate OFF→ON
and ON→OFF. This is a repeated warm question, with no estimate of generalization.

From the repository root, install pump_mcp/requirements.txt in a Python 3.12
environment. Run these servers in separate terminals with the model file present.

```bash
llama-server -m Qwen3-4B-Q4_K_M.gguf -a qwen -c 8192 -np 1 --port 18181 --no-cache-prompt --chat-template-kwargs '{"enable_thinking":false}'
llama-server -m Qwen3-4B-Q4_K_M.gguf -a qwen -c 8192 -np 1 --port 18182 --cache-prompt --chat-template-kwargs '{"enable_thinking":false}'
python -m workflow.bench_op05 --out local_runs/op05-repeat
```

Use fresh output directories. Each trial retains the full workflow receipts.
The benchmark requires reported cached-token counts and stops on an invalid
workflow, missing counts, unexpected hits with caching off or zero hits in a
measured cache-on trial.

## What the archived L4 measurements show

From the [document-first measurements](../literature_agent/hpml%20work/README.md),
each arm covers 240 attempts and 1,440 requests, including unsuccessful attempts.

| Mean | OFF | ON |
|---|---:|---:|
| First token per request | 0.999 s | 0.297 s |
| Remaining request time | 19.262 s | 18.512 s |
| Total per request | 20.261 s | 18.808 s |
| Output tokens per request | 322.0 | 318.2 |
| Time per subsequent token | 60.22 ms | 58.17 ms |
| Wall time per literature claim | 68.31 s | 64.99 s |

The first token accounts for 4.93% of mean baseline request time. At unchanged
remaining time, saving 0.703 s would cut mean request time by about 3.47%.
Prefix reuse skips work on shared input tokens. Autoregressive generation
continues for hundreds of tokens. Output length and time per subsequent token
also changed. Remaining time is measured as request seconds minus streamed TTFT
and includes client overhead. Neither interval isolates GPU work.

Five extractions overlap with up to four in flight before synthesis.
Their durations cannot be added to predict wall time. The 70.3% reduction in
request TTFT and 4.86% reduction in claim time have different denominators.
The L4 claim measurement excludes simulation and joint judgment.

## GPU profiling on NVIDIA L4

![OP05 CUDA kernel activity with prefix caching off and on](l4_profile/OP05-L4.png)

The cache reused 576 of 636 prompt tokens (90.57%). In the 64-token run,
decoding accounted for 95.56% of baseline GPU kernel time. Prefix caching
saved 101.61 ms on the first step and 1.89 ms on the next 63 steps combined.

| GPU kernel activity | Cache off | Cache on | Reduction |
|---|---:|---:|---:|
| Single-token run | 163.31 ms | 63.77 ms | 60.95% |
| First step of the 64-token run | 165.34 ms | 63.73 ms | 61.46% |
| Decode steps 2–64 | 3,557.06 ms | 3,555.17 ms | 0.05% |
| Entire 64-token run | 3,722.40 ms | 3,618.90 ms | 2.78% |

We collected one trace per setting on an NVIDIA L4 with driver 580.196.07,
PyTorch 2.13.0+cu130 and vLLM 0.31.0. The prompt hash matched across all
four traces. The 64-token outputs first differed at token 48. Restricting
the comparison to matching decode steps 2–47 gives 2,597.53 ms off and
2,595.63 ms on. These measurements show where the GPU spent time in this
example. They do not estimate run-to-run variability or memory bandwidth.

### Reproduce the figure without a GPU

The [four worker traces](l4_profile/results/) retain CUDA kernel events only.
They omit host metadata, file paths and CPU activity. Each directory includes
the run metadata and generated token IDs. See the [kernel totals](l4_profile/results/kernels.json)
and [stage timings](l4_profile/stages.json). The analysis uses the end of
each `_post_update_kernel` as a step boundary and checks that the summed
step times match the union of kernel intervals for the full run.

Run from the repository root in an environment with Matplotlib installed.

```bash
python workflow/l4_profile/analyze.py
```

### Collect a new CUDA comparison

On a dedicated L4 with vLLM 0.31.0, CUDA-enabled PyTorch and CUPTI, run from
the repository root. Each command starts a fresh Qwen2.5-7B-Instruct BF16
engine. The [vLLM torch profiler](https://github.com/vllm-project/vllm/blob/v0.31.0/vllm/config/profiler.py)
runs inside the worker. Startup and a different claim sharing the same
document-first prefix are outside the trace.

```bash
set -e
for n in 1 64; do
  for mode in off on; do
    python -m workflow.profile_prefix local_runs/l4 "$mode" "$n"
  done
done
python -m workflow.profile_prefix local_runs/l4 compare
```

Open the worker traces in Perfetto for stream and kernel details.
The comparison writes timeline.svg and kernels.json. Each panel aligns
the first kernel to zero and uses one scale for both arms. Busy time is the
union of CUDA kernel intervals across streams. Span includes idle gaps between
the first and last kernels. The single-token panel includes prefill and
first-token generation. The longer panel adds 63 decode steps. Compare the
two cache settings within each panel and check cached counts and output IDs.
Do not interpret profiled times as uninstrumented latency.

This is a mechanism check with one OP05 prompt and fixed lengths. The
archived six-request workload used different documents and concurrency.
Only the separate OP05 experiment includes CUDA traces. The original 80-claim benchmark recorded client timings and sampled GPU activity.
