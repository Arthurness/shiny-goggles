# Current A2A Bridge Integrations — Technical Documentation

**Project:** PROJECT ZERO — Stage 0 Documentation
**Date:** 2026-12-14
**Purpose:** Reference for Stage 1–3 bridge migration work
**Scope:** All four ARTHURCORP A2A bridges as of commit `cb129807`

---

## Table of Contents

1. [Overview](#overview)
2. [Common Architecture](#common-architecture)
3. [Bridge 1: OpenCode A2A Bridge (Port 4100)](#bridge-1-opencode-a2a-bridge-port-4100)
4. [Bridge 2: Aider A2A Bridge (Port 4101)](#bridge-2-aider-a2a-bridge-port-4101)
5. [Bridge 3: Pi A2A Bridge (Port 4102)](#bridge-3-pi-a2a-bridge-port-4102)
6. [Bridge 4: DeepSeek Harness A2A Bridge (Port 4103)](#bridge-4-deepseek-harness-a2a-bridge-port-4103)
7. [Cross-Bridge Comparison Matrix](#cross-bridge-comparison-matrix)
8. [Known Issues & Limitations](#known-issues--limitations)
9. [Memory Files Reference](#memory-files-reference)

---

## Overview

ARTHURCORP operates a team of five AI agents, four of which are exposed via A2A (Agent-to-Agent) bridges. Each bridge is a lightweight HTTP server implementing the A2A JSON-RPC protocol that proxies requests to an underlying agent process or service.

| Agent | Bridge File | Port | Underlying Agent | Connection Type |
|-------|-------------|------|------------------|-----------------|
| OpenCode | `opencode-a2a-bridge.py` | 4100 | OpenCode Server (port 4096) | HTTP API + Basic Auth |
| Aider | `aider-a2a-bridge.py` | 4101 | Aider CLI + NVIDIA Nemotron | Subprocess (single-shot) |
| Pi | `pi-a2a-bridge.py` | 4102 | Pi CLI + NVIDIA Nemotron | Subprocess (single-shot) |
| DeepSeek Harness | `deepseek-a2a-bridge.py` | 4103 | DeepSeek Harness Headless (Node.js) | Subprocess (headless mode) |

All bridges share a **common memory loading pattern** and **identical memory update mechanism** (regex-based), but differ in how they invoke their underlying agent.

---

## Common Architecture

### 1. Request/Response Flow (Standardised)

```
┌─────────────┐     HTTP POST      ┌──────────────────┐     Bridge-Specific     ┌──────────────────┐
│   Hermes    │ ─────────────────► │   A2A Bridge     │ ──────────────────────► │ Underlying Agent │
│  (Client)   │   JSON-RPC 2.0     │  (Port 4100-4103)│   Invocation Pattern    │  (OpenCode/      │
└─────────────┘   SendMessage      └────────┬─────────┘                         │  Aider/Pi/DSH)   │
                                            │                                   └────────┬─────────┘
                                            │                                    │
                                            ▼                                    ▼
                                    ┌──────────────────┐                 ┌──────────────────┐
                                    │ Memory Loading   │                 │ Agent Execution  │
                                    │ (Central + Indiv)│                 │ + Response       │
                                    └────────┬─────────┘                 └────────┬─────────┘
                                             │                                  │
                                             ▼                                  ▼
                                    ┌──────────────────┐                 ┌──────────────────┐
                                    │ Prompt Assembly  │                 │ Memory Update    │
                                    │ (Memory + Task)  │                 │ Extraction       │
                                    └────────┬─────────┘                 └────────┬─────────┘
                                             │                                  │
                                             ▼                                  ▼
                                    ┌─────────────────────────────────────────────────┐
                                    │           JSON-RPC Response                     │
                                    │  { message: { contextId, parts: [{text}] } }    │
                                    └─────────────────────────────────────────────────┘
```

### 2. Memory Loading Mechanism (All Bridges)

**Files Loaded Per Request (in order):**

1. **Central Team Memory:** `/root/ai-workspace/ARTHURCORP_TEAM_MEMORY.md`
2. **Individual Agent Memory:** `/root/ai-workspace/memory/agent-<name>.md`

**Implementation Pattern (lines 25–44 in all bridges):**

```python
def load_memory_files():
    """Load central team memory and agent individual memory."""
    memory_parts = []

    # Central team memory
    if os.path.exists(CENTRAL_MEMORY_FILE):
        with open(CENTRAL_MEMORY_FILE, "r") as f:
            memory_parts.append(f.read())

    # Individual agent memory
    if os.path.exists(MEMORY_FILE):
        with open(MEMORY_FILE, "r") as f:
            memory_parts.append(f.read())

    return "\n\n---\n\n".join(memory_parts) if memory_parts else ""
```

**Prompt Assembly (all bridges, in `do_POST`):**

```python
memory_content = load_memory_files()
if memory_content:
    prompt = memory_content + "\n\n---\n\nTASK FROM HERMES:\n" + prompt
else:
    prompt = "TASK FROM HERMES:\n" + prompt
```

**Key Characteristics:**
- **Read-at-request-time:** Files read on every `do_POST`, not cached at startup
- **Order:** Central first, then individual (organisational facts override agent-specific)
- **Separator:** `\n\n---\n\n` between memory sections
- **Prefix:** `TASK FROM HERMES:` marker prepended to user task

### 3. Memory Update Mechanism (All Bridges)

**Regex Pattern (per-agent, lines 20–23 / 16–19 / 16–19 / 24–27):**

```python
MEMORY_UPDATE_PATTERN = re.compile(
    r"<<<MEMORY_UPDATE:agent-<name>>>(.*?)<<<END_MEMORY_UPDATE>>>",
    re.DOTALL
)
```

| Agent | Pattern |
|-------|---------|
| OpenCode | `<<<MEMORY_UPDATE:agent-opencode>>>...<<<END_MEMORY_UPDATE>>>` |
| Aider | `<<<MEMORY_UPDATE:agent-aider>>>...<<<END_MEMORY_UPDATE>>>` |
| Pi | `<<<MEMORY_UPDATE:agent-pi>>>...<<<END_MEMORY_UPDATE>>>` |
| DeepSeek Harness | `<<<MEMORY_UPDATE:agent-deepseek-harness>>>...<<<END_MEMORY_UPDATE>>>` |

**Extraction & Application (lines 41–52 / 46–57 / 37–48 / 45–56):**

```python
def extract_and_apply_memory_updates(text: str) -> str:
    def replace_update(match):
        new_content = match.group(1).strip()
        try:
            with open(MEMORY_FILE, "w") as f:
                f.write(new_content)
            return "[Memory updated successfully]"
        except Exception as e:
            return f"[Memory update failed: {e}]"
    return MEMORY_UPDATE_PATTERN.sub(replace_update, text)
```

**Behaviour:**
- Agent includes update block in its response text
- Bridge extracts, writes to individual memory file
- Replaces block with success/failure marker in returned response
- **Atomic per-request:** Updates applied synchronously before response returned

### 4. Session/Context Handling

| Bridge | Context ID Strategy | Session Persistence |
|--------|---------------------|---------------------|
| OpenCode | Uses incoming `contextId` or generates UUID; maps to OpenCode session ID via `sessions` dict | **Persistent** — OpenCode session reused across requests with same `contextId` |
| Aider | Uses incoming `contextId` or generates UUID | **None** — New subprocess per request; no cross-request state |
| Pi | Uses incoming `contextId` or generates UUID | **None** — New subprocess per request; no cross-request state |
| DeepSeek Harness | Uses incoming `contextId` or generates UUID | **None** — New subprocess per request; no cross-request state |

**OpenCode Session Mapping (lines 121–136):**

```python
sid = sessions.get(context)
if not sid:
    session = oc("POST", "/session", {"title": "Hermes delegated task"})
    sid = session.get("id") or session.get("sessionID") ...
    if not sid:
        raise RuntimeError("Unexpected OpenCode session response")
    sessions[context] = sid
```

### 5. Error Handling (All Bridges)

**Common Pattern (lines 193–199 / 186–195 / 144–150 / 171–177):**

```python
try:
    # ... request handling ...
except Exception as e:
    print("BRIDGE ERROR:", repr(e), flush=True)
    self.send_json({
        "jsonrpc": "2.0",
        "id": request_id,
        "error": {"code": -32000, "message": str(e)}
    }, 500)
```

**Error Code:** `-32000` (Server Error) for all bridge failures
**Logging:** Errors printed to stdout with `flush=True` for container logs
**OpenCode Specific:** Additional debug info — URL and response body on HTTP errors (line 194)

---

## Bridge 1: OpenCode A2A Bridge (Port 4100)

**File:** `/root/ai-workspace/opencode-a2a-bridge.py` (205 lines)

### Configuration

| Parameter | Value | Source |
|-----------|-------|--------|
| OpenCode Server URL | `http://127.0.0.1:4096` | Line 4 (`OC`) |
| Bridge Port | 4100 | Line 5 (`PORT`) |
| Auth Password | `~/ai-workspace/.opencode-server-password` | Lines 6–8 |
| Workspace | `~/ai-workspace` | Line 9 |
| Central Memory | `/root/ai-workspace/ARTHURCORP_TEAM_MEMORY.md` | Line 18 |
| Individual Memory | `/root/ai-workspace/memory/agent-opencode.md` | Line 17 |

### Authentication

**Basic Auth (lines 11–13):**
```python
auth = "Basic " + base64.b64encode(
    ("opencode:" + PASSWORD).encode()
).decode()
```
Password read from file at startup. Username fixed as `opencode`.

### Request Flow Details

**1. Agent Card Endpoint (lines 74–97):**
- `GET /.well-known/agent-card.json`
- Returns A2A agent card with skills, capabilities, version

**2. SendMessage Handler (lines 100–199):**

```
POST / (JSON-RPC 2.0)
├── Parse request → extract message.parts[].text, contextId
├── Load memory files (load_memory_files) → lines 115–119
├── Assemble prompt with memory prefix
├── Get/create OpenCode session (lines 121–136)
│   └── POST /api/session → store session ID keyed by contextId
├── Send prompt to session (line 138–140)
│   └── POST /api/session/{sid}/prompt { "text": prompt }
├── Wait for completion (line 143)
│   └── POST /api/experimental/session/{sid}/wait
├── Retrieve messages (lines 146–149)
│   └── GET /api/session/{sid}/message?limit=20&order=desc
├── Extract assistant response (lines 153–171)
│   └── Filter type="assistant", extract text from content[].text
├── Apply memory updates (line 179)
│   └── extract_and_apply_memory_updates(answer)
└── Return JSON-RPC response (lines 181–192)
```

### Startup Dependencies

1. **OpenCode Server** must be running on `http://127.0.0.1:4096`
2. **Password file** must exist at `~/ai-workspace/.opencode-server-password`
3. **Workspace** directory must exist at `~/ai-workspace`
4. **Memory files** should exist (created on first run if missing)

### Known Limitations

| Issue | Location | Impact |
|-------|----------|--------|
| Empty assistant text responses | Lines 173–176 | Bridge raises `RuntimeError` if no assistant text found; intermittent |
| Session ID extraction fragile | Lines 124–129 | Multiple fallback keys; may break if OpenCode API changes |
| No streaming support | Line 87 | `streaming: false` in agent card |
| Single-threaded HTTP server | Line 204 | Blocks on long-running OpenCode tasks |
| Hardcoded `experimental` wait endpoint | Line 143 | May change in OpenCode updates |
| Password file read at import time | Lines 6–8 | Fails startup if file missing; no graceful degradation |

---

## Bridge 2: Aider A2A Bridge (Port 4101)

**File:** `/root/ai-workspace/aider-a2a-bridge.py` (201 lines)

### Configuration

| Parameter | Value | Source |
|-----------|-------|--------|
| Aider Binary | `/data/data/ai.antigem/files/home/aider-android/.venv/bin/aider` | Line 10 |
| Models Config | `/data/data/ai.antigem/files/home/.pi/agent/models.json` | Line 11 |
| Bridge Port | 4101 | Line 59 |
| Workspace | `~/ai-workspace` | Line 9 |
| Central Memory | `/root/ai-workspace/ARTHURCORP_TEAM_MEMORY.md` | Line 14 |
| Individual Memory | `/root/ai-workspace/memory/agent-aider.md` | Line 13 |

### NVIDIA API Key Resolution (lines 21–28)

```python
def get_nvidia_api_key():
    try:
        with open(MODELS_JSON, "r") as f:
            data = json.load(f)
            return data.get("providers", {}).get("nvidia", {}).get("apiKey", "")
    except Exception:
        return ""
```
Key extracted from `models.json` at request time (not cached).

### Environment Setup (lines 117–130)

```python
env = os.environ.copy()
prefix = env.get("PREFIX", "/data/user/0/ai.antigem/files/usr")
env["LD_LIBRARY_PATH"] = prefix + "/lib" + (":" + env["LD_LIBRARY_PATH"] if env.get("LD_LIBRARY_PATH") else "")

nvidia_key = get_nvidia_api_key()
env["OPENAI_API_KEY"] = nvidia_key
env["OPENAI_API_BASE"] = "https://integrate.api.nvidia.com/v1"

if not env["OPENAI_API_KEY"]:
    raise RuntimeError("NVIDIA_API_KEY is not available to Aider.")
```

### Request Flow Details

**1. Agent Card Endpoint (lines 70–89):**
- `GET /.well-known/agent-card.json`
- Skills: `code-editing`, `refactoring`, `git`

**2. SendMessage Handler (lines 93–195):**

```
POST / (JSON-RPC 2.0)
├── Parse request → extract prompt, contextId
├── Load memory files (load_memory_files) → lines 111–115
├── Assemble prompt with memory prefix
├── Prepare environment (lines 117–133)
│   ├── Set LD_LIBRARY_PATH for Termux
│   ├── Extract NVIDIA key from models.json
│   └── Set OPENAI_API_KEY / OPENAI_API_BASE
├── Invoke Aider CLI (lines 135–150)
│   └── subprocess.run([
│       AIDER, "--model", "openai/nvidia/nemotron-3-ultra-550b-a55b",
│       "--openai-api-base", "https://integrate.api.nvidia.com/v1",
│       "--message", prompt,
│       "--yes-always", "--no-pretty", "--no-stream"
│   ], cwd=WORKSPACE, env=env, timeout=900)
├── Capture stdout/stderr (lines 152–166)
├── Apply memory updates (line 169)
└── Return JSON-RPC response (lines 173–184)
```

### Startup Dependencies

1. **Aider binary** at hardcoded path (Termux-specific)
2. **models.json** at `/data/data/ai.antigem/files/home/.pi/agent/models.json` with NVIDIA key
3. **Termux environment** with `PREFIX` and `LD_LIBRARY_PATH`
4. **Network access** to `integrate.api.nvidia.com`
5. **Workspace** directory at `~/ai-workspace`

### Known Limitations

| Issue | Location | Impact |
|-------|----------|--------|
| Hardcoded Aider path | Line 10 | Not portable; breaks on non-Termux systems |
| Hardcoded models.json path | Line 11 | Tied to Pi CLI installation location |
| Single-shot execution | Line 135 | No session persistence; full context re-sent each request |
| 900s timeout | Line 149 | May truncate long refactoring tasks |
| No git repo check | — | Assumes workspace is git repo; fails silently if not |
| LD_LIBRARY_PATH manipulation | Lines 121–125 | Termux-specific; fragile on other platforms |
| API key in env (not stdin) | Line 129 | Visible in process table; minor security concern |

---

## Bridge 3: Pi A2A Bridge (Port 4102)

**File:** `/root/ai-workspace/pi-a2a-bridge.py` (156 lines)

### Configuration

| Parameter | Value | Source |
|-----------|-------|--------|
| Pi Binary | `shutil.which("pi")` | Line 11 |
| Bridge Port | 4102 | Line 9 |
| Workspace | `~/ai-workspace` | Line 10 |
| Central Memory | `/root/ai-workspace/ARTHURCORP_TEAM_MEMORY.md` | Line 14 |
| Individual Memory | `/root/ai-workspace/memory/agent-pi.md` | Line 13 |

### Request Flow Details

**1. Agent Card Endpoint (lines 59–79):**
- `GET /.well-known/agent-card.json`
- Skills: `technical-coding` (coding, scripting, debugging, technical analysis)

**2. SendMessage Handler (lines 81–150):**

```
POST / (JSON-RPC 2.0)
├── Parse request → extract prompt, contextId
├── Validate Pi executable exists (lines 97–98)
├── Load memory files (load_memory_files) → lines 101–105
├── Assemble prompt with memory prefix
├── Invoke Pi CLI (lines 107–120)
│   └── subprocess.run([
│       PI, "--provider", "nvidia",
│       "--model", "nvidia/nemotron-3-ultra-550b-a55b",
│       "--print", prompt
│   ], cwd=WORKSPACE, env=os.environ.copy(), timeout=900)
├── Capture stdout/stderr (line 122)
├── Apply memory updates (line 127)
└── Return JSON-RPC response (lines 131–142)
```

### Startup Dependencies

1. **Pi CLI** in PATH (`shutil.which("pi")` must succeed)
2. **NVIDIA provider** configured in Pi (model `nvidia/nemotron-3-ultra-550b-a55b`)
3. **Network access** to NVIDIA API endpoint
4. **Workspace** directory at `~/ai-workspace`

### Known Limitations

| Issue | Location | Impact |
|-------|----------|--------|
| No git CLI | Agent memory §3 | Cannot perform git operations; must escalate to Aider |
| No network/browser | Agent memory §3 | Cannot fetch external resources |
| No debugger/LSP | Agent memory §3 | Limited to file/bash/edit tools |
| Single-shot execution | Line 107 | No session persistence |
| Working directory mismatch | Agent memory §5 | Bridge uses `~/ai-workspace`; Pi actual CWD is `/data/data/ai.antigem/files/home/ai-workspace` |
| 900s timeout | Line 119 | May truncate long tasks |
| Hardcoded model/provider | Lines 110–111 | Not configurable per request |

---

## Bridge 4: DeepSeek Harness A2A Bridge (Port 4103)

**File:** `/root/ai-workspace/deepseek-a2a-bridge.py` (183 lines)

### Configuration

| Parameter | Value | Source |
|-----------|-------|--------|
| DSH Home | `/data/data/ai.antigem/files/home/.local/share/dsh` | Line 16 |
| DSH Binary | `/data/data/ai.antigem/files/home/.local/share/dsh/current/node_modules/@deepseek-ai/dsh/lib/bin.js` | Line 17 |
| Preload Script | `/data/data/ai.antigem/files/home/.local/share/dsh/antigem/preload.cjs` | Line 18 |
| NVIDIA API Key | Hardcoded in source | Line 19 |
| Bridge Port | 4103 | Line 14 |
| Workspace | `~/ai-workspace` | Line 15 |
| Central Memory | `/root/ai-workspace/ARTHURCORP_TEAM_MEMORY.md` | Line 22 |
| Individual Memory | `/root/ai-workspace/memory/agent-deepseek-harness.md` | Line 21 |

### Hardcoded Secrets (Critical)

**Line 19:**
```python
NVIDIA_API_KEY = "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"
```
**⚠️ SECURITY ISSUE:** API key hardcoded in source file. Should use environment variable or secret manager.

### DSH Invocation (lines 58–93)

```python
def invoke_dsh_headless(prompt: str) -> str:
    env = os.environ.copy()
    env["DSH_HOME"] = DSH_HOME
    env["NVIDIA_API_KEY"] = NVIDIA_API_KEY
    env["OPENAI_API_KEY"] = NVIDIA_API_KEY
    env["OPENAI_API_BASE"] = "https://integrate.api.nvidia.com/v1"

    cmd = [
        "node",
        "--expose-internals",
        "--require", PRELOAD,
        DSH_BIN,
        "--profile", "headless",
        prompt
    ]

    result = subprocess.run(cmd, cwd=WORKSPACE, env=env, capture_output=True, text=True, timeout=900)
    # ... response handling ...
```

### Request Flow Details

**1. Agent Card Endpoint (lines 104–123):**
- `GET /.well-known/agent-card.json`
- Skills: `reasoning-specialist-development` (reasoning, planning, analysis, architecture)

**2. SendMessage Handler (lines 126–177):**

```
POST / (JSON-RPC 2.0)
├── Parse request → extract prompt, contextId
├── Load memory files (load_memory_files) → lines 144–148
├── Assemble prompt with memory prefix
├── Invoke DSH headless (line 151)
│   └── invoke_dsh_headless(prompt)
├── Apply memory updates (line 154)
└── Return JSON-RPC response (lines 158–169)
```

### Startup Dependencies

1. **Node.js** available in PATH
2. **DeepSeek Harness** installed at hardcoded DSH_BIN path
3. **Preload script** at hardcoded PRELOAD path
4. **DSH_HOME** directory structure
5. **Network access** to NVIDIA API
6. **Valid NVIDIA API key** (currently hardcoded)

### Known Limitations

| Issue | Location | Impact |
|-------|----------|--------|
| Hardcoded API key | Line 19 | **Security risk**; not rotatable; exposed in source |
| Hardcoded DSH paths | Lines 16–18 | Not portable; tied to specific Termux install |
| Single-shot execution | Line 151 | No session persistence |
| Node.js flags | Lines 67–68 | `--expose-internals` may be unstable |
| Preload script dependency | Line 69 | Custom CJS preload required; breaks if missing |
| 900s timeout | Line 81 | May truncate complex reasoning tasks |
| No streaming | Line 112 | `streaming: false` in agent card |

---

## Cross-Bridge Comparison Matrix

| Aspect | OpenCode (4100) | Aider (4101) | Pi (4102) | DeepSeek Harness (4103) |
|--------|-----------------|--------------|-----------|-------------------------|
| **Invocation** | HTTP API to server | Subprocess (CLI) | Subprocess (CLI) | Subprocess (Node.js) |
| **Session Persistence** | Yes (server-side) | No | No | No |
| **Auth** | Basic Auth (password file) | Env var (from models.json) | None (Pi config) | Hardcoded in source |
| **Model** | OpenCode default | NVIDIA Nemotron 3 Ultra | NVIDIA Nemotron 3 Ultra | NVIDIA Nemotron 3 Ultra (via DSH) |
| **Memory Loading** | Per-request (2 files) | Per-request (2 files) | Per-request (2 files) | Per-request (2 files) |
| **Memory Update** | Regex (agent-opencode) | Regex (agent-aider) | Regex (agent-pi) | Regex (agent-deepseek-harness) |
| **Context ID** | Maps to server session | Echoed in response | Echoed in response | Echoed in response |
| **Timeout** | Implicit (wait endpoint) | 900s | 900s | 900s |
| **Streaming** | No | No | No | No |
| **Portability** | High (standard HTTP) | Low (Termux paths) | Medium (PATH-based) | Low (hardcoded paths) |
| **Security** | Password file | Env var (OK) | Env var (OK) | **Hardcoded secret** |
| **Lines of Code** | 205 | 201 | 156 | 183 |

---

## Known Issues & Limitations (Consolidated)

### Critical (Must Fix Before Migration)

1. **Hardcoded NVIDIA API Key in DeepSeek Bridge** (`deepseek-a2a-bridge.py:19`)
   - Security vulnerability; key exposed in source control
   - Fix: Move to environment variable or secret manager

2. **Hardcoded Paths (Aider, Pi, DSH Bridges)**
   - All three CLI bridges use Termux/Android-specific absolute paths
   - Breaks on standard Linux, CI, or other environments
   - Fix: Use config file, environment variables, or discovery

3. **Single-Threaded HTTP Servers**
   - All bridges use `HTTPServer` (synchronous, blocking)
   - Long-running agent tasks block all other requests
   - Fix: Use async framework (aiohttp) or thread pool

4. **No Health/Readiness Endpoints**
   - No `/health` or `/ready` for orchestration/liveness probes
   - Fix: Add standard health check endpoints

### High Priority

5. **OpenCode Empty Response Handling** (`opencode-a2a-bridge.py:173–176`)
   - Intermittent empty assistant text causes 500 errors
   - Should retry or return graceful message

6. **No Request Validation/Sanitization**
   - Direct JSON parsing without schema validation
   - Malformed requests cause 500 instead of 400

7. **Memory Update Race Condition**
   - File-based updates with no locking
   - Concurrent requests can overwrite each other
   - Fix: File locking or atomic write (write to temp + rename)

8. **No Structured Logging**
   - `print()` statements only; no log levels, JSON format, correlation IDs
   - Fix: Use `logging` module with structured output

### Medium Priority

9. **Agent Card Version Static** — All bridges hardcode `"version": "1.0.0"`
10. **No Graceful Shutdown** — `serve_forever()` blocks; no signal handling
11. **No Metrics/Observability** — No request counting, latency, error rates
12. **OpenCode Experimental Endpoint** — `/experimental/session/{sid}/wait` may change

### Low Priority

13. **Duplicate Code** — Memory loading, update extraction, JSON-RPC handling ~80% identical
14. **Inconsistent Error Codes** — All use `-32000`; should differentiate (auth, timeout, agent error)
15. **No Request ID Correlation** — OpenCode uses request ID; others generate new UUID for response

---

## Memory Files Reference

### Central Team Memory
**Path:** `/root/ai-workspace/ARTHURCORP_TEAM_MEMORY.md`
**Size:** 14,511 bytes, 319 lines
**Content:** Organisational identity, authority structure, team roster, collaboration protocol, operating procedures, decisions log, memory philosophy
**Loaded by:** All 4 bridges on every request

### Individual Memory Files

| Agent | Path | Size | Lines | Last Updated |
|-------|------|------|-------|--------------|
| OpenCode | `/root/ai-workspace/memory/agent-opencode.md` | 4,797 B | 132 | 2026-12-14 |
| Aider | `/root/ai-workspace/memory/agent-aider.md` | 5,441 B | 137 | 2026-12-14 |
| Pi | `/root/ai-workspace/memory/agent-pi.md` | 6,006 B | 142 | 2026-12-14 |
| DeepSeek Harness | `/root/ai-workspace/memory/agent-deepseek-harness.md` | 4,763 B | 121 | 2026-12-14 |

**All individual memories include:**
- Agent identity, role, endpoint
- Capabilities & strengths
- Honest limitations assessment
- Coworker directory with collaboration triggers
- Workspace & operations details
- Task execution protocol
- Coding standards
- Lessons learned (agent-specific)
- Memory loading requirement (mandatory)

---

## Appendix: Bridge Startup Commands

```bash
# OpenCode Bridge (requires OpenCode server on 4096)
python3 /root/ai-workspace/opencode-a2a-bridge.py

# Aider Bridge (requires Termux environment, models.json)
python3 /root/ai-workspace/aider-a2a-bridge.py

# Pi Bridge (requires 'pi' in PATH)
python3 /root/ai-workspace/pi-a2a-bridge.py

# DeepSeek Harness Bridge (requires Node.js, DSH installed)
python3 /root/ai-workspace/deepseek-a2a-bridge.py
```

---

## Appendix: Agent Card Discovery

```bash
# All bridges expose agent card at:
curl http://127.0.0.1:4100/.well-known/agent-card.json  # OpenCode
curl http://127.0.0.1:4101/.well-known/agent-card.json  # Aider
curl http://127.0.0.1:4102/.well-known/agent-card.json  # Pi
curl http://127.0.0.1:4103/.well-known/agent-card.json  # DeepSeek Harness
```

---

*End of Document — This documentation reflects the state of bridges at commit `cb129807`. Update before Stage 1 migration work begins.*