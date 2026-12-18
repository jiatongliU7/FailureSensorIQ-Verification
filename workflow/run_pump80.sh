#!/usr/bin/env bash
# Run from a client environment after preflight and a live vLLM probe.
set -euo pipefail
cd "$(dirname "$0")/.."
for mode in expanded abstract; do
  python -u -m workflow.pump_batch "$mode" --name "cloud_$mode" \
    --vllm http://127.0.0.1:8000/v1 --workers 4 --prepare skip
done
python -u -m workflow.prepare_pump
