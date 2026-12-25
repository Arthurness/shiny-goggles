#!/data/data/ai.antigem/files/usr/bin/bash

PREFIX="/data/user/0/ai.antigem/files/usr"
W="$HOME/ai-workspace"
LOG="$W/logs"

mkdir -p "$LOG"
export LD_LIBRARY_PATH="$PREFIX/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"

port_open() {
    python -c "import socket; s=socket.socket(); s.settimeout(1); r=s.connect_ex(('127.0.0.1',$1)); s.close(); raise SystemExit(0 if r == 0 else 1)"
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

# Hermes inside Ubuntu Proot
echo "Checking Hermes gateway..."

HERMES_STATUS="$(proot-distro login ubuntu \
  --bind "$HOME/hermes-source:/root/hermes-source" \
  --bind "$HOME/ai-workspace:/root/ai-workspace" \
  -- bash -lc 'cd /root/hermes-source && export PATH="/root/.local/bin:$PATH" && uv run hermes gateway status 2>&1')"

if printf '%s\n' "$HERMES_STATUS" | grep -q 'PID'; then
    echo "Hermes gateway already running."
else
    echo "Starting Hermes gateway..."
    nohup proot-distro login ubuntu \
      --bind "$HOME/hermes-source:/root/hermes-source" \
      --bind "$HOME/ai-workspace:/root/ai-workspace" \
      -- bash -lc 'cd /root/hermes-source && export PATH="/root/.local/bin:$PATH" && uv run hermes gateway run' \
      > "$LOG/hermes-gateway.log" 2>&1 &
fi

echo
echo "===== WORKSHOP STARTUP SENT ====="
echo "OpenCode: 4096 | A2A: 4100"
echo "Aider: A2A 4101"
echo "Pi: A2A 4102"
echo "DeepSeek Harness: A2A 4103"
echo "Hermes: Ubuntu Proot"
echo "Logs: $LOG"

printf "\nOpen Hermes CLI? [Y/N]: "
IFS= read -r answer

case "$answer" in
    [Yy]|[Yy][Ee][Ss])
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

