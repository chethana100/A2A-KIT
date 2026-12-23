#!/usr/bin/env bash
# Starts both agents as separate processes, then runs the demo client.
set -euo pipefail
cd "$(dirname "$0")/.."
export CALC_API_KEY="${CALC_API_KEY:-demo-secret-123}"
PY=.venv/bin/python
trap 'kill $(jobs -p) 2>/dev/null || true' EXIT
$PY -m a2a_kit.cli serve --config examples/agent_calculator/agent.yaml > /tmp/calc.log 2>&1 &
$PY -m a2a_kit.cli serve --config examples/agent_planner/agent.yaml > /tmp/planner.log 2>&1 &
sleep 2
$PY scripts/demo_client.py
