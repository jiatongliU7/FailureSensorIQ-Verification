#!/bin/sh
# Install the declared runtime into a project-local environment.
set -eu
TASK_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
TASK_ENV=${WORKFLOW_ENV:-"$TASK_ROOT/.venv-workflow"}
TASK_PYTHON=${WORKFLOW_PYTHON:-python3}
"$TASK_PYTHON" -c 'import sys; assert sys.version_info >= (3, 11), "Python 3.11+ is required"'
if [ ! -x "$TASK_ENV/bin/python" ]; then
    "$TASK_PYTHON" -m venv "$TASK_ENV"
fi
"$TASK_ENV/bin/python" -m pip install -r "$TASK_ROOT/workflow/requirements.txt"
"$TASK_ENV/bin/python" -m pip check
cd "$TASK_ROOT"
"$TASK_ENV/bin/python" -B -m workflow.run preflight \
    --claim workflow/op05_unbalance_archive.json --simulation mcp --literature none
printf '\nSetup complete. Run ./workflow/start.sh for the archived integration.\n'
