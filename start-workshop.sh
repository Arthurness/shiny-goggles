#!/data/data/ai.antigem/files/usr/bin/bash

PREFIX="/data/user/0/ai.antigem/files/usr"
W="$HOME/ai-workspace"
LOG="$W/logs"

mkdir -p "$LOG"
export LD_LIBRARY_PATH="$PREFIX/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"

port_open() {
    python -c "import socket; s=socket.socket(); s.settimeout(1); r=s.connect_ex(('127.0.0.1',$1)); s.close(); raise SystemExit(0 if r == 0 else 1)"
}
# ─── LIFELINE Degraded Mode Indicator ──────────────────────────────────────
lifeline_degraded_indicator() {
    local degraded_status
    degraded_status="$(python3 -c "
import urllib.request, json, sys
try:
    req = urllib.request.Request('http://127.0.0.1:4104/v1/status')
    with urllib.request.urlopen(req, timeout=3) as r:
        data = json.loads(r.read().decode())
    degraded = data.get('degraded_mode', False)
    reason = data.get('degraded_reason', '')
    print('1' if degraded else '0')
    if degraded and reason:
        print(reason)
except:
    print('0')
" 2>/dev/null)"

    local is_degraded=$(echo "$degraded_status" | head -1)
    local reason=$(echo "$degraded_status" | tail -1)

    if [ "$is_degraded" = "1" ]; then
        echo
        echo "╔══════════════════════════════════════════════════════════════════════╗"
        echo "║  ⚠  LIFELINE DEGRADED MODE ACTIVE                                     ║"
        echo "║  Reason: ${reason:-"unknown"} $(printf '%*s' $((64 - ${#reason})) '')║"
        echo "║  Some AI providers unavailable — tasks queued for recovery            ║"
        echo "║  Check Control Centre (port 4110) for details                         ║"
        echo "╚══════════════════════════════════════════════════════════════════════╝"
        echo
    fi
}

start_service() {
    NAME="$1"
    PORT="$2"
    COMMAND="$3"

    if port_open "$PORT"; then
        echo "$NAME already running."
    else
        echo "Starting $NAME..."
        nohup bash -c "$COMMAND" > "$LOG/$NAME.log" 2>&1 &
    fi
}

echo "===== ARTHURCORP WORKSHOP ====="

# OpenCode
start_service opencode-server 4096 \
'opencode serve --hostname 127.0.0.1 --port 4096'

sleep 2

start_service opencode-a2a 4100 \
'python "$HOME/ai-workspace/opencode-a2a-bridge.py"'

# Aider
export NVIDIA_API_KEY="$(python -c 'import json,pathlib; print(json.loads((pathlib.Path.home()/".pi/agent/models.json").read_text())["providers"]["nvidia"]["apiKey"])')"
export OPENAI_API_KEY="$NVIDIA_API_KEY"

start_service aider-a2a 4101 \
'export NVIDIA_API_KEY="$NVIDIA_API_KEY"; export OPENAI_API_KEY="$OPENAI_API_KEY"; export LD_LIBRARY_PATH="$LD_LIBRARY_PATH"; python "$HOME/ai-workspace/aider-a2a-bridge.py"'

# Pi A2A bridge
start_service pi-a2a 4102 \
'python "$HOME/ai-workspace/pi-a2a-bridge.py"'

# DeepSeek Harness A2A bridge
start_service deepseek-a2a 4103 \
  'export DSH_HOME="/data/data/ai.antigem/files/home/.local/share/dsh"; export NVIDIA_API_KEY="$NVIDIA_API_KEY"; export OPENAI_API_KEY="$OPENAI_API_KEY"; export LD_LIBRARY_PATH="$LD_LIBRARY_PATH"; python "$HOME/ai-workspace/deepseek-a2a-bridge.py"'

# Cline A2A bridge
start_service cline-a2a 4106 \
  'python "$HOME/ai-workspace/cline-a2a-bridge.py"'

# ─── LIFELINE Supervisor (Stage 5 Integration) ─────────────────────────────
echo "Checking LIFELINE supervisor..."

LIFELINE_STATUS="$(python3 -c "
import urllib.request, json, sys
try:
    req = urllib.request.Request('http://127.0.0.1:4104/health')
    with urllib.request.urlopen(req, timeout=3) as r:
        data = json.loads(r.read().decode())
    print('healthy' if data.get('status') == 'healthy' else 'unhealthy')
except:
    print('offline')
" 2>/dev/null || echo 'offline')"

if [ "$LIFELINE_STATUS" = "healthy" ]; then
    echo "LIFELINE supervisor already running."
else
    echo "Starting LIFELINE supervisor..."
    if [ -f "$HOME/ai-workspace/project-lifeline/start-supervisor.sh" ]; then
        bash "$HOME/ai-workspace/project-lifeline/start-supervisor.sh"
    else
        echo "WARNING: LIFELINE start-supervisor.sh not found"
    fi
fi

# Verify LIFELINE readiness
for i in {1..5}; do
    READY="$(python3 -c "
import urllib.request, json
try:
    req = urllib.request.Request('http://127.0.0.1:4104/ready')
    with urllib.request.urlopen(req, timeout=3) as r:
        data = json.loads(r.read().decode())
    print('ready' if data.get('ready') else 'not_ready')
except:
    print('error')
" 2>/dev/null || echo 'error')"
    if [ "$READY" = "ready" ]; then
        echo "LIFELINE supervisor ready."
        break
    fi
    sleep 1
done
if [ "$READY" != "ready" ]; then
    echo "WARNING: LIFELINE supervisor not fully ready (degraded mode may apply)"
fi

# Control Centre Dashboard (Stage 6)
start_service control-centre 4110 \
  'cd "$HOME/ai-workspace/control-centre-v2" && python start.py'

# Hermes inside Ubuntu Proot
echo "Checking Hermes gateway..."

HERMES_STATUS="$(proot-distro login ubuntu \
  --bind "$HOME/hermes-source:/root/hermes-source" \
  --bind "$HOME/ai-workspace:/root/ai-workspace" \
  -- bash -lc 'cd /root/hermes-source && /root/hermes-source/.venv/bin/hermes gateway status 2>&1')"

if printf '%s\n' "$HERMES_STATUS" | grep -q 'PID'; then
    echo "Hermes gateway already running."
else
    echo "Starting Hermes gateway..."
    nohup proot-distro login ubuntu \
      --bind "$HOME/hermes-source:/root/hermes-source" \
      --bind "$HOME/ai-workspace:/root/ai-workspace" \
      -- bash -lc 'cd /root/hermes-source && /root/hermes-source/.venv/bin/hermes gateway run' \
      > "$LOG/hermes-gateway.log" 2>&1 &
fi

echo
echo "===== WORKSHOP STARTUP SENT ====="
echo "OpenCode: 4096 | A2A: 4100"
echo "Aider: A2A 4101"
echo "Pi: A2A 4102"
echo "DeepSeek Harness: A2A 4103"
echo "Cline: A2A 4106"
echo "Hermes: Ubuntu Proot"
echo "LIFELINE: 4104"
echo "Control Centre: 4110"
echo "Logs: $LOG"

# Show degraded mode indicator if active
lifeline_degraded_indicator

printf "\nOpen Hermes CLI? [Y/N]: "
IFS= read -r answer

case "$answer" in
    [Yy]|[Yy][Ee][Ss])
        echo
        cat "$HOME/ai-workspace/ARTHURCORP_BANNER.txt"
        echo
        echo "          ARTHURCORP"
        echo "          HERMES PROJECT MANAGER"
        echo
        echo "Opening Hermes CLI..."
        exec proot-distro login ubuntu \
          --bind "$HOME/hermes-source:/root/hermes-source" \
          --bind "$HOME/ai-workspace:/root/ai-workspace" \
          -- bash -lc 'cd /root/hermes-source && export PATH="/root/.local/bin:$PATH" && uv run hermes'
        ;;
    *)
        echo "Workshop is running. Hermes CLI not opened."
        ;;
esac