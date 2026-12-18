#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
case "${1:-}" in
  prepare) python -m workflow.wide_prepare ;;
  verify) python -m workflow.wide_preflight
          python -u -m workflow.wide_batch --name wide_probe --probe
          python -u -m workflow.wide_batch ;;
  compare) python -m workflow.wide_compare ;;
  *) echo "Usage: $0 {prepare|verify|compare}" >&2; exit 2 ;;
esac
