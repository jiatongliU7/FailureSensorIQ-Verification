"""Offline reproduction. Supply the extracted pump_parallel_data directory and a fresh output path."""

import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent


def call(script, *args):
    subprocess.run([sys.executable, str(root / script), *map(str, args)], check=True)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("python run_all.py DATA_ROOT NEW_OUTPUT")
    data, out = map(lambda p: Path(p).resolve(), sys.argv[1:])
    call("benchmark.py", data, out)
    call("envelope.py", data, out)
    call("mat_check.py", data, out)
    call("replay.py", data, out)
    call("summarize.py", out)
    call("figures.py", out)
    call("report.py", out)
