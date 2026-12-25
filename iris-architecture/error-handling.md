# Iris Error Handling

## Failure Modes and Mitigations

### 1. Bridge Not Running

**Detection:** `GET /health` returns non-200 or connection refused

**Handling:**
- Bridge shown as offline (🔴) in agent status panel
- Tasks cannot be routed to offline bridge
- User sees: "Bridge X is offline. Please start it and try again."

### 2. Bridge Task Timeout

**Detection:** POST request exceeds 60s timeout

**Handling:**
- Task marked as `failed`
- Error message: "Request timed out"
- User can retry the task

### 3. NVIDIA API 404 / Provider Error

**Detection:** Bridge returns error from NVIDIA API

**Handling:**
- Bridges already handle this internally with fallbacks:
  - Aider: CLI → NVIDIA direct → stdlib code review
  - DeepSeek: DSH skip → NVIDIA direct → stdlib architecture review
  - Cline: CLI timeout → NVIDIA direct
- User gets a response either way

### 4. Network Down

**Detection:** `fetch` throws connection error

**Handling:**
- All bridges shown as offline
- User notified: "No bridges available. Start the ARTHURCORP workshop first."

### 5. Invalid JSON Response

**Detection:** Bridge returns non-JSON or malformed JSON

**Handling:**
- Treated as error: "Invalid response from bridge"
- Task marked as failed

### 6. Task Queue Corruption

**Detection:** tasks.json unreadable

**Handling:**
- Starts with empty task queue
- Logs warning to console

## Prevention

| Issue | Prevention |
|-------|-----------|
| Bridge hangs on task | 30s CLI timeout, 60s HTTP timeout |
| Bridge crashes on disconnect | BrokenPipeError handling in base.py |
| NVIDIA rate limit | Bridge catches 429, falls back to stdlib |
| Missing API key | Auto-load from Pi's models.json |

## Debugging

If a bridge isn't responding:

1. Check `/health` endpoint: `curl http://127.0.0.1:{port}/health`
2. Check bridge logs: `tail -f /root/ai-workspace/logs/{agent}-a2a.log`
3. Restart the bridge: `python3 {agent}-a2a-bridge.py --port {port}`
4. Verify NVIDIA_API_KEY is set or models.json exists
