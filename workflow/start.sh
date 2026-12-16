#!/bin/sh
# With no arguments, run the explicit archived integration; otherwise forward CLI arguments.
set -eu
TASK_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
TASK_ENV=${WORKFLOW_ENV:-"$TASK_ROOT/.venv-workflow"}
if [ ! -x "$TASK_ENV/bin/python" ]; then
    printf 'Run ./workflow/setup.sh first.\n' >&2
    exit 2
fi
cd "$TASK_ROOT"
if [ "$#" -eq 0 ]; then
    TASK_ID=$("$TASK_ENV/bin/python" -c 'from uuid import uuid4; print(uuid4().hex[:12])')
    printf 'Running archived MCP-to-judge integration; no live model or new simulation.\n' >&2
    exec "$TASK_ENV/bin/python" -B -m workflow.run run \
        --claim workflow/op05_unbalance_archive.json --simulation mcp --literature none \
        --out "local_runs/archive_$TASK_ID"
fi
exec "$TASK_ENV/bin/python" -B -m workflow.run "$@"
