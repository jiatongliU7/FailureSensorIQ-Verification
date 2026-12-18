#!/usr/bin/env bash
# Recompute the published summaries. Keep generated figures outside the source tree.
set -euo pipefail
cd "$(dirname "$0")/.."
python_bin="${PYTHON:-.venv-workflow/bin/python}"
if [[ $# -gt 1 || ( $# -eq 1 && $1 != --l4-only ) ]]; then
    echo "Usage: bash scripts/verify_results.sh [--l4-only]" >&2
    exit 2
fi
if [[ ! -x "$python_bin" ]]; then
    echo "Set PYTHON to the absolute path of a Python environment with requirements.txt installed." >&2
    exit 2
fi
if ! "$python_bin" -c 'import sys; sys.exit(not __debug__)'; then
    echo "Enable Python assertions to verify the records." >&2
    exit 2
fi
mkdir -p local_runs
work=$(mktemp -d local_runs/check.XXXXXXXX)
cp -R "literature_agent/hpml work" "$work/l4"
MPLBACKEND=Agg MPLCONFIGDIR="$PWD/local_runs/mpl" "$python_bin" "$work/l4/analyze_l4.py"
echo "Rebuilt figures in $work/l4"
if [[ "${1:-}" == "--l4-only" ]]; then exit 0; fi
zip=local_runs/pump80-evidence-v1.zip
if [[ ! -f "$zip" ]]; then
    curl -fsSL 'https://github.com/jiatongliU7/FailureSensorIQ-Verification/releases/download/pump80-data-v1/pump80-evidence-v1.zip' -o "$work/data.zip"
    zip="$work/data.zip"
fi
"$python_bin" - "$zip" <<'PY'
import hashlib
import sys
from pathlib import Path
from zipfile import ZipFile

archive = Path(sys.argv[1])
if hashlib.sha256(archive.read_bytes()).hexdigest() != "ba63b02ae233663bb0ff85446d3ccdb927346bfb5ec6dbd2148ffa3f1391135b":
    raise SystemExit("Unexpected release checksum. Inspect the ZIP before continuing.")
with ZipFile(archive) as data:
    for member in data.namelist():
        path = Path("local_runs/pump80-data") / member
        if path.exists() and path.read_bytes() != data.read(member):
            raise SystemExit(f"Local record differs from the release: {path}")
    for member in data.namelist():
        if not (Path("local_runs/pump80-data") / member).exists():
            data.extract(member, "local_runs/pump80-data")
PY
"$python_bin" workflow/evaluations/2026-12-17-pump80-l4/verify.py
"$python_bin" workflow/evaluations/2026-12-17-wide80/verify.py
