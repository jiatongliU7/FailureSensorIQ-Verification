#!/bin/sh
# MATLAB's V8_PYTHON entry point, only for opt-in native simulation.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
if [ "$1" = "$root/pump_simulator/src/python/case_features.py" ]; then
    shift
    echo 'Workflow shared spectrum: simulation_optimization/shared_features.py' >&2
    exec "$WORKFLOW_FEATURE_PYTHON" "$root/simulation_optimization/shared_features.py" "$@"
fi
exec "$WORKFLOW_FEATURE_PYTHON" "$@"
