#!/usr/bin/env bash
# LIFELINE Supervisor Startup Script
# Part of ARTHURCORP PROJECT LIFELINE — Stage 1

set -euo pipefail

WORKSPACE="$HOME/ai-workspace"
LIFELINE_DIR="$WORKSPACE/project-lifeline"
LOG_DIR="$LIFELINE_DIR/logs"
PID_FILE="$LIFELINE_DIR/supervisor.pid"
SUPERVISOR_PY="$LIFELINE_DIR/supervisor.py"

mkdir -p "$LOG_DIR"

echo "===== LIFELINE SUPERVISOR STARTUP ====="
echo "Workspace: $WORKSPACE"
echo "LIFELINE:  $LIFELINE_DIR"
echo "Log dir:   $LOG_DIR"

# Check if already running
if [[ -f "$PID_FILE" ]]; then
    PID=$(cat "$PID_FILE" 2>/dev/null || echo "")
    if [[ -n "$PID" ]] && kill -0 "$PID" 2>/dev/null; then
        echo "LIFELINE supervisor already running (PID: $PID)"
        exit 0
    else
        echo "Stale PID file found, removing..."
        rm -f "$PID_FILE"
    fi
fi

# Check supervisor.py exists
if [[ ! -f "$SUPERVISOR_PY" ]]; then
    echo "ERROR: Supervisor not found at $SUPERVISOR_PY"
    exit 1
fi

# Start supervisor
echo "Starting LIFELINE supervisor..."
cd "$LIFELINE_DIR"
nohup python3 "$SUPERVISOR_PY" > "$LOG_DIR/supervisor.log" 2>&1 &
SUPERVISOR_PID=$!

# Wait a moment and verify it started
sleep 2

if kill -0 "$SUPERVISOR_PID" 2>/dev/null; then
    echo "$SUPERVISOR_PID" > "$PID_FILE"
    echo "LIFELINE supervisor started (PID: $SUPERVISOR_PID)"
    
    # Wait for health endpoint
    for i in {1..10}; do
        if curl -sf "http://127.0.0.1:4104/health" >/dev/null 2>&1; then
            echo "Health endpoint responding"
            break
        fi
        sleep 1
    done
    
    echo "===== LIFELINE SUPERVISOR READY ====="
    echo "API:      http://127.0.0.1:4104/v1"
    echo "Health:   http://127.0.0.1:4104/health"
    echo "Ready:    http://127.0.0.1:4104/ready"
    echo "Status:   http://127.0.0.1:4104/v1/status"
    echo "Logs:     $LOG_DIR/supervisor.log"
    echo "PID file: $PID_FILE"
else
    echo "ERROR: Supervisor failed to start"
    cat "$LOG_DIR/supervisor.log"
    exit 1
fi