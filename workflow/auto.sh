#!/bin/sh
# Fresh live literature + exact archived MCP pair + model-assessed joint judgment.
set -eu
TASK_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
TASK_ENV=${WORKFLOW_ENV:-"$TASK_ROOT/.venv-workflow"}
if [ ! -x "$TASK_ENV/bin/python" ]; then
    "$TASK_ROOT/workflow/setup.sh"
fi
cd "$TASK_ROOT"
exec "$TASK_ENV/bin/python" -B -m workflow.auto "$@"
