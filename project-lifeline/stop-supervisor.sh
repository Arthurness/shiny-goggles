#!/usr/bin/env bash
# LIFELINE Supervisor Shutdown Script
# Part of ARTHURCORP PROJECT LIFELINE — Stage 1

set -euo pipefail

WORKSPACE="$HOME/ai-workspace"
LIFELINE_DIR="$WORKSPACE/project-lifeline"
PID_FILE="$LIFELINE_DIR/supervisor.pid"

echo "===== LIFELINE SUPERVISOR SHUTDOWN ====="

if [[ ! -f "$PID_FILE" ]]; then
    echo "PID file not found, supervisor may not be running"
    exit 0
fi

PID=$(cat "$PID_FILE" 2>/dev/null || echo "")

if [[ -z "$PID" ]]; then
    echo "Invalid PID file"
    rm -f "$PID_FILE"
    exit 0
fi

if ! kill -0 "$PID" 2>/dev/null; then
    echo "Process $PID not running, cleaning up PID file"
    rm -f "$PID_FILE"
    exit 0
fi

echo "Stopping supervisor (PID: $PID)..."
kill -TERM "$PID"

# Wait for graceful shutdown
for i in {1..10}; do
    if ! kill -0 "$PID" 2>/dev/null; then
        echo "Supervisor stopped gracefully"
        rm -f "$PID_FILE"
        echo "===== SHUTDOWN COMPLETE ====="
        exit 0
    fi
    sleep 1
done

# Force kill if still running
echo "Supervisor did not stop gracefully, forcing..."
kill -KILL "$PID" 2>/dev/null || true
sleep 1

if kill -0 "$PID" 2>/dev/null; then
    echo "ERROR: Failed to stop supervisor"
    exit 1
else
    echo "Supervisor force-stopped"
    rm -f "$PID_FILE"
    echo "===== SHUTDOWN COMPLETE ====="
fi