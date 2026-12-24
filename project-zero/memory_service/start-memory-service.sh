#!/usr/bin/env bash
# PROJECT ZERO - Start Central Memory Service (port 4105)
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="$DIR/memory_service.pid"
LOG_FILE="$DIR/memory_service.log"
DB_PATH="$DIR/memory.db"
PORT="${MEMORY_SERVICE_PORT:-4105}"
HOST="${MEMORY_SERVICE_HOST:-127.0.0.1}"

if [ -f "$PID_FILE" ]; then
  OLD_PID="$(cat "$PID_FILE" 2>/dev/null || true)"
  if [ -n "$OLD_PID" ] && kill -0 "$OLD_PID" 2>/dev/null; then
    echo "Memory service already running (PID $OLD_PID)"
    exit 0
  fi
  rm -f "$PID_FILE"
fi

echo "Starting memory service on ${HOST}:${PORT} ..."
nohup python3 "$DIR/memory_service.py" \
  --host "$HOST" \
  --port "$PORT" \
  --db-path "$DB_PATH" \
  --pid-file "$PID_FILE" \
  >>"$LOG_FILE" 2>&1 &
SHELL_PID=$!
disown "$SHELL_PID" 2>/dev/null || true

# Wait for health endpoint
for i in $(seq 1 50); do
  if command -v curl >/dev/null 2>&1; then
    if curl -fsS "http://${HOST}:${PORT}/api/v1/health" >/dev/null 2>&1; then
      echo "Memory service healthy (PID $(cat "$PID_FILE" 2>/dev/null || echo "$SHELL_PID"))"
      exit 0
    fi
  else
    # Python fallback health probe
    if python3 - "$HOST" "$PORT" <<'PY' >/dev/null 2>&1
import sys, urllib.request
host, port = sys.argv[1], sys.argv[2]
urllib.request.urlopen(f"http://{host}:{port}/api/v1/health", timeout=1).read()
PY
    then
      echo "Memory service healthy (PID $(cat "$PID_FILE" 2>/dev/null || echo "$SHELL_PID"))"
      exit 0
    fi
  fi
  sleep 0.2
done

echo "ERROR: Memory service failed to become healthy. See $LOG_FILE" >&2
tail -n 40 "$LOG_FILE" >&2 || true
exit 1
