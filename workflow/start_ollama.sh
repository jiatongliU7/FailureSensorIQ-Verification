#!/bin/sh
set -eu
TASK_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
TASK_BIN=${OLLAMA_EXECUTABLE:-"$TASK_ROOT/.runtime/ollama/ollama"}
if [ ! -x "$TASK_BIN" ]; then
    printf 'Ollama executable missing. Set OLLAMA_EXECUTABLE to your installed official runtime.\n' >&2
    exit 2
fi
export OLLAMA_HOST=127.0.0.1:11434
export OLLAMA_NO_CLOUD=1
export OLLAMA_MODELS="$TASK_ROOT/.runtime/models"
export OLLAMA_CONTEXT_LENGTH=8192
exec "$TASK_BIN" serve
