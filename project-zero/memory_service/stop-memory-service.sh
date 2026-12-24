#!/usr/bin/env bash
# PROJECT ZERO - Stop Central Memory Service
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="$DIR/memory_service.pid"

if [ ! -f "$PID_FILE" ]; then
  echo "Memory service not running (no PID file)"
  exit 0
fi

PID="$(cat "$PID_FILE" 2>/dev/null || true)"
if [ -z "$PID" ]; then
  rm -f "$PID_FILE"
  echo "Removed stale PID file"
  exit 0
fi

if ! kill -0 "$PID" 2>/dev/null; then
  rm -f "$PID_FILE"
  echo "Removed stale PID file (process $PID not running)"
  exit 0
fi

echo "Stopping memory service (PID $PID)..."
kill -TERM "$PID"

for i in $(seq 1 50); do
  if ! kill -0 "$PID" 2>/dev/null; then
    rm -f "$PID_FILE"
    echo "Memory service stopped cleanly"
    exit 0
  fi
  sleep 0.2
done

echo "ERROR: memory service did not stop in time; sending SIGKILL" >&2
kill -KILL "$PID" 2>/dev/null || true
rm -f "$PID_FILE"
exit 1
