#!/usr/bin/env bash
# Run inside the dedicated GPU environment. No public inference listener.
set -euo pipefail
export VLLM_NO_USAGE_STATS=1 HF_HUB_DISABLE_TELEMETRY=1 DO_NOT_TRACK=1
cache=--enable-prefix-caching
if [[ "${1:-}" == "--control" ]]; then cache=--no-enable-prefix-caching; fi
exec vllm serve Qwen/Qwen2.5-7B-Instruct --host 127.0.0.1 --port 8000 \
  "$cache" --dtype bfloat16 --gpu-memory-utilization 0.92 \
  --max-model-len 32768 --max-num-seqs 8 --generation-config vllm
