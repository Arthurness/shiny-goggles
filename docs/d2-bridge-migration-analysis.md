# PROJECT ZERO STAGE 0 — D2 Bridge Migration Analysis
## Document Current Memory Loading Patterns & Identify D2 Migration Requirements

**Version:** 1.0
**Date:** 2026-12-14
**Author:** Hermes (Chief PM & Orchestrator)
**Purpose:** Guide Pi's Stage 3 bridge integration work (Agent Integration)

---

## Executive Summary

**PROJECT ZERO Decision D2 (Arthur-Approved):** Every A2A bridge MUST load all 3 memory layers:
1. **Organisation Memory** — `ARTHURCORP_TEAM_MEMORY.md` (central, all agents)
2. **Project Memory** — `PROJECT_MEMORY.md` (active project state)
3. **Individual Agent Memory** — `memory/agent-<name>.md` (agent-specific)

**Current State:** All 4 bridges load only 2 layers (Organisation + Individual). Project memory is NOT loaded.

**Required Migration:** Add project memory loading + dual-mode (service primary, file fallback) + session memory via A2A `contextId` + service POST for memory updates.

---

## 1. Current `load_memory_files()` Implementation in Each Bridge

### 1.1 Aider Bridge (`/root/ai-workspace/aider-a2a-bridge.py`)

**Lines 30–44:**
```python
def load_memory_files():
    """Load central team memory and Aider individual memory."""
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

**Constants (lines 13–14):**
```python
MEMORY_FILE = os.path.join(WORKSPACE, "memory", "agent-aider.md")
CENTRAL_MEMORY_FILE = os.path.join(WORKSPACE, "ARTHURCORP_TEAM_MEMORY.md")
```

**Usage (lines 110–115):**
```python
# Load and prepend memory files
memory_content = load_memory_files()
if memory_content:
    prompt = memory_content + "\n\n---\n\nTASK FROM HERMES:\n" + prompt
else:
    prompt = "TASK FROM HERMES:\n" + prompt
```

**Memory Update Pattern (lines 16–19):**
```python
MEMORY_UPDATE_PATTERN = re.compile(
    r"<<<MEMORY_UPDATE:agent-aider>>>(.*?)<<<END_MEMORY_UPDATE>>>",
    re.DOTALL
)
```

**Update Application (lines 46–57):**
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

---

### 1.2 OpenCode Bridge (`/root/ai-workspace/opencode-a2a-bridge.py`)

**Lines 25–39:**
```python
def load_memory_files():
    """Load central team memory and OpenCode individual memory."""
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

**Constants (lines 17–18):**
```python
MEMORY_FILE = os.path.join(WORKSPACE, "memory", "agent-opencode.md")
CENTRAL_MEMORY_FILE = os.path.join(WORKSPACE, "ARTHURCORP_TEAM_MEMORY.md")
```

**Usage (lines 114–119):**
```python
# Load and prepend memory files
memory_content = load_memory_files()
if memory_content:
    prompt = memory_content + "\n\n---\n\nTASK FROM HERMES:\n" + prompt
else:
    prompt = "TASK FROM HERMES:\n" + prompt
```

**Memory Update Pattern (lines 20–23):**
```python
MEMORY_UPDATE_PATTERN = re.compile(
    r"<<<MEMORY_UPDATE:agent-opencode>>>(.*?)<<<END_MEMORY_UPDATE>>>",
    re.DOTALL
)
```

**Update Application (lines 41–52):** Identical pattern, writes to `MEMORY_FILE`.

---

### 1.3 Pi Bridge (`/root/ai-workspace/pi-a2a-bridge.py`)

**Lines 21–35:**
```python
def load_memory_files():
    """Load central team memory and Pi individual memory."""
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

**Constants (lines 13–14):**
```python
MEMORY_FILE = os.path.join(WORKSPACE, "memory", "agent-pi.md")
CENTRAL_MEMORY_FILE = os.path.join(WORKSPACE, "ARTHURCORP_TEAM_MEMORY.md")
```

**Usage (lines 100–105):**
```python
# Load and prepend memory files
memory_content = load_memory_files()
if memory_content:
    prompt = memory_content + "\n\n---\n\nTASK FROM HERMES:\n" + prompt
else:
    prompt = "TASK FROM HERMES:\n" + prompt
```

**Memory Update Pattern (lines 16–19):**
```python
MEMORY_UPDATE_PATTERN = re.compile(
    r"<<<MEMORY_UPDATE:agent-pi>>>(.*?)<<<END_MEMORY_UPDATE>>>",
    re.DOTALL
)
```

---

### 1.4 DeepSeek Harness Bridge (`/root/ai-workspace/deepseek-a2a-bridge.py`)

**Lines 29–43:**
```python
def load_memory_files():
    """Load central team memory and DeepSeek Harness individual memory."""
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

**Constants (lines 21–22):**
```python
MEMORY_FILE = os.path.join(WORKSPACE, "memory", "agent-deepseek-harness.md")
CENTRAL_MEMORY_FILE = os.path.join(WORKSPACE, "ARTHURCORP_TEAM_MEMORY.md")
```

**Usage (lines 143–148):**
```python
# Load and prepend memory files
memory_content = load_memory_files()
if memory_content:
    prompt = memory_content + "\n\n---\n\nTASK FROM HERMES:\n" + prompt
else:
    prompt = "TASK FROM HERMES:\n" + prompt
```

**Memory Update Pattern (lines 24–27):**
```python
MEMORY_UPDATE_PATTERN = re.compile(
    r"<<<MEMORY_UPDATE:agent-deepseek-harness>>>(.*?)<<<END_MEMORY_UPDATE>>>",
    re.DOTALL
)
```

---

### 1.5 Summary Comparison Table

| Bridge | Central Memory File | Individual Memory File | Project Memory | Lines (load_memory_files) |
|--------|---------------------|------------------------|----------------|---------------------------|
| Aider | `ARTHURCORP_TEAM_MEMORY.md` | `memory/agent-aider.md` | ❌ MISSING | 30–44 |
| OpenCode | `ARTHURCORP_TEAM_MEMORY.md` | `memory/agent-opencode.md` | ❌ MISSING | 25–39 |
| Pi | `ARTHURCORP_TEAM_MEMORY.md` | `memory/agent-pi.md` | ❌ MISSING | 21–35 |
| DeepSeek Harness | `ARTHURCORP_TEAM_MEMORY.md` | `memory/agent-deepseek-harness.md` | ❌ MISSING | 29–43 |

**All 4 bridges share IDENTICAL structure** — only constant names differ.

---

## 2. Exact Changes Needed Per Bridge to Add Project Memory Loading

### 2.1 Required Constant Addition (All Bridges)

Add after existing constants:
```python
PROJECT_MEMORY_FILE = os.path.join(WORKSPACE, "PROJECT_MEMORY.md")
```

### 2.2 Modified `load_memory_files()` (All Bridges)

**New implementation:**
```python
def load_memory_files():
    """Load all 3 memory layers: organisation, project, individual."""
    memory_parts = []

    # Layer 1: Organisation memory (central team memory)
    if os.path.exists(CENTRAL_MEMORY_FILE):
        with open(CENTRAL_MEMORY_FILE, "r") as f:
            memory_parts.append(f"=== ORGANISATION MEMORY ===\n{f.read()}")

    # Layer 2: Project memory (active project state)
    if os.path.exists(PROJECT_MEMORY_FILE):
        with open(PROJECT_MEMORY_FILE, "r") as f:
            memory_parts.append(f"=== PROJECT MEMORY ===\n{f.read()}")

    # Layer 3: Individual agent memory
    if os.path.exists(MEMORY_FILE):
        with open(MEMORY_FILE, "r") as f:
            memory_parts.append(f"=== INDIVIDUAL MEMORY ({os.path.basename(MEMORY_FILE)}) ===\n{f.read()}")

    return "\n\n---\n\n".join(memory_parts) if memory_parts else ""
```

### 2.3 Per-Bridge Change Summary

| Bridge | File | New Constant Line | Modified Function Lines | Update Pattern Variable |
|--------|------|-------------------|------------------------|------------------------|
| Aider | `aider-a2a-bridge.py` | After line 14 | 30–44 → 30–52 | `MEMORY_UPDATE_PATTERN` |
| OpenCode | `opencode-a2a-bridge.py` | After line 18 | 25–39 → 25–47 | `MEMORY_UPDATE_PATTERN` |
| Pi | `pi-a2a-bridge.py` | After line 14 | 21–35 → 21–43 | `MEMORY_UPDATE_PATTERN` |
| DeepSeek | `deepseek-a2a-bridge.py` | After line 22 | 29–43 → 29–51 | `MEMORY_UPDATE_PATTERN` |

---

## 3. Dual-Mode Loading Design (Service Primary, File Fallback)

### 3.1 Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                    A2A Bridge (per agent)                       │
├─────────────────────────────────────────────────────────────────┤
│  load_memory_files()                                            │
│       │                                                         │
│       ▼                                                         │
│  ┌─────────────┐      FAIL (timeout/404/500)      ┌──────────┐  │
│  │ Memory      │ ────────────────────────────────► │ File     │  │
│  │ Service     │    Fallback to local files        │ Fallback │  │
│  │ (port 4104) │                                    │          │  │
│  └─────────────┘                                    └──────────┘  │
│       │                                                         │
│       ▼ SUCCESS                                                 │
│  Returns structured memory records                              │
└─────────────────────────────────────────────────────────────────┘
```

### 3.2 Memory Service API Contract (Port 4104)

**GET `/memory/load`**
```
Query Parameters:
- agent: string (e.g., "aider", "opencode", "pi", "deepseek-harness", "hermes")
- context_id: string (A2A contextId for session memory)
- layers: string (comma-separated: "org,project,individual,session")

Response (200):
{
  "org": "organisation memory content",
  "project": "project memory content",
  "individual": "individual agent memory content",
  "session": "session-specific memory content",
  "version": 123,
  "timestamp": "2026-12-14T..."
}
```

**POST `/memory/update`**
```
Body:
{
  "agent": "aider",
  "context_id": "ctx-abc123",
  "layer": "individual",  // or "project", "session"
  "content": "new memory content",
  "base_version": 123  // optimistic locking
}

Response (200):
{
  "success": true,
  "new_version": 124,
  "timestamp": "2026-12-14T..."
}

Response (409 Conflict):
{
  "success": false,
  "error": "VERSION_CONFLICT",
  "current_version": 125,
  "current_content": "..."
}
```

### 3.3 Dual-Mode Implementation

```python
import urllib.request
import urllib.error
import json

MEMORY_SERVICE_URL = os.environ.get("MEMORY_SERVICE_URL", "http://127.0.0.1:4104")
MEMORY_SERVICE_TIMEOUT = 5  # seconds

def load_memory_files():
    """Load all 3 memory layers with dual-mode: service primary, file fallback."""
    memory_parts = []
    used_service = False

    # Try memory service first
    try:
        agent_name = get_agent_name()  # "aider", "opencode", etc.
        context_id = get_current_context_id()  # from A2A request

        url = f"{MEMORY_SERVICE_URL}/memory/load?agent={agent_name}&context_id={context_id}&layers=org,project,individual,session"
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=MEMORY_SERVICE_TIMEOUT) as resp:
            data = json.loads(resp.read().decode())
            if data.get("org"):
                memory_parts.append(f"=== ORGANISATION MEMORY ===\n{data['org']}")
            if data.get("project"):
                memory_parts.append(f"=== PROJECT MEMORY ===\n{data['project']}")
            if data.get("individual"):
                memory_parts.append(f"=== INDIVIDUAL MEMORY ===\n{data['individual']}")
            if data.get("session"):
                memory_parts.append(f"=== SESSION MEMORY (context: {context_id}) ===\n{data['session']}")
            used_service = True
    except Exception as e:
        print(f"Memory service unavailable, falling back to files: {e}", flush=True)

    # File fallback (original logic) — only if service failed
    if not used_service:
        if os.path.exists(CENTRAL_MEMORY_FILE):
            with open(CENTRAL_MEMORY_FILE, "r") as f:
                memory_parts.append(f"=== ORGANISATION MEMORY ===\n{f.read()}")

        if os.path.exists(PROJECT_MEMORY_FILE):
            with open(PROJECT_MEMORY_FILE, "r") as f:
                memory_parts.append(f"=== PROJECT MEMORY ===\n{f.read()}")

        if os.path.exists(MEMORY_FILE):
            with open(MEMORY_FILE, "r") as f:
                memory_parts.append(f"=== INDIVIDUAL MEMORY ===\n{f.read()}")

    return "\n\n---\n\n".join(memory_parts) if memory_parts else ""
```

### 3.4 Memory Update via Service POST

```python
def submit_memory_update(layer: str, new_content: str, context_id: str, base_version: int) -> bool:
    """Submit memory update to service (replaces local file write)."""
    try:
        agent_name = get_agent_name()
        url = f"{MEMORY_SERVICE_URL}/memory/update"
        payload = json.dumps({
            "agent": agent_name,
            "context_id": context_id,
            "layer": layer,
            "content": new_content,
            "base_version": base_version
        }).encode()
        req = urllib.request.Request(
            url,
            data=payload,
            method="POST",
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=MEMORY_SERVICE_TIMEOUT) as resp:
            data = json.loads(resp.read().decode())
            return data.get("success", False)
    except urllib.error.HTTPError as e:
        if e.code == 409:
            # Version conflict — agent should re-read and retry
            conflict_data = json.loads(e.read().decode())
            print(f"Memory version conflict: {conflict_data}", flush=True)
        return False
    except Exception as e:
        print(f"Memory service update failed: {e}", flush=True)
        return False
```

### 3.5 Modified `extract_and_apply_memory_updates()`

```python
def extract_and_apply_memory_updates(text: str, context_id: str) -> str:
    """Extract memory update blocks and submit to service (with file fallback)."""
    def replace_update(match):
        new_content = match.group(1).strip()
        # Determine which layer to update based on pattern
        layer = determine_layer_from_pattern(match.group(0))

        # Try service first
        if submit_memory_update(layer, new_content, context_id, get_current_version()):
            return "[Memory updated via service]"

        # Fallback to local file write
        try:
            target_file = get_target_file_for_layer(layer)
            with open(target_file, "w") as f:
                f.write(new_content)
            return "[Memory updated locally (service unavailable)]"
        except Exception as e:
            return f"[Memory update failed: {e}]"

    return MEMORY_UPDATE_PATTERN.sub(replace_update, text)
```

---

## 4. Session Memory Integration via A2A `contextId`

### 4.1 Current Context ID Usage

All 4 bridges already extract and propagate `contextId`:

```python
# Aider (line 171)
context = message.get("contextId") or str(uuid.uuid4())

# OpenCode (line 106)
context = msg.get("contextId") or str(uuid.uuid4())

# Pi (line 129)
context = message.get("contextId") or str(uuid.uuid4())

# DeepSeek (line 156)
context = message.get("contextId") or str(uuid.uuid4())
```

**Session storage:** OpenCode bridge maintains `sessions` dict mapping `contextId` → OpenCode session ID.

### 4.2 Session Memory Requirements (Decision D3)

Per `PROJECT_MEMORY.md` Section 7, Decision D3: **Per A2A context_id**

Session memory should store:
- Task history within the conversation
- Intermediate findings/decisions
- Agent-specific context for this session
- Cross-agent shared session state

### 4.3 Integration Design

**Bridge changes needed:**

1. **Pass `context_id` to memory loading:**
```python
def load_memory_files(context_id: str = None):
    # Include context_id in service query
    url = f"{MEMORY_SERVICE_URL}/memory/load?agent={agent_name}&context_id={context_id}&layers=org,project,individual,session"
```

2. **Capture session memory at task boundaries:**
```python
def capture_session_memory(context_id: str, task_prompt: str, agent_response: str):
    """Store task/response pair in session memory."""
    session_entry = {
        "context_id": context_id,
        "timestamp": datetime.utcnow().isoformat(),
        "task": task_prompt[:500],  # truncate
        "response": agent_response[:500],
        "agent": get_agent_name()
    }
    submit_memory_update("session", json.dumps(session_entry), context_id, 0)
```

3. **Memory service session storage schema:**
```sql
CREATE TABLE session_memory (
    context_id TEXT PRIMARY KEY,
    agent TEXT NOT NULL,
    entries TEXT NOT NULL,  -- JSON array of session entries
    version INTEGER DEFAULT 0,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

---

## 5. Migration Risk Assessment Per Bridge

### 5.1 Risk Matrix

| Risk | Aider | OpenCode | Pi | DeepSeek | Mitigation |
|------|-------|----------|-----|----------|------------|
| **Bridge fails to start** | MEDIUM | MEDIUM | LOW | MEDIUM | Dual-mode fallback; file-only mode works |
| **Memory service unavailable** | HIGH | HIGH | HIGH | HIGH | File fallback is primary during Stage 3 |
| **Context ID propagation broken** | LOW | MEDIUM | LOW | LOW | Already working; add tests |
| **Memory update race conditions** | HIGH | HIGH | HIGH | HIGH | Service handles optimistic locking |
| **Context window explosion** | MEDIUM | MEDIUM | MEDIUM | MEDIUM | Service summarisation; selective loading |
| **Regex pattern mismatch** | LOW | LOW | LOW | LOW | Patterns are agent-specific, well-tested |
| **Subprocess timeout** | MEDIUM | LOW | MEDIUM | MEDIUM | Service calls have 5s timeout |
| **Session memory not isolated** | MEDIUM | MEDIUM | MEDIUM | MEDIUM | Service scopes by context_id |

### 5.2 Per-Bridge Detailed Assessment

#### Aider Bridge (`aider-a2a-bridge.py`)
- **Complexity:** MEDIUM — Uses subprocess with custom env setup
- **Risk:** NVIDIA API key resolution from `models.json` adds failure point
- **Memory service integration:** Straightforward HTTP calls in `do_POST`
- **Session handling:** Creates new `context` per request if missing
- **Mitigation:** Keep file fallback; test with service down

#### OpenCode Bridge (`opencode-a2a-bridge.py`)
- **Complexity:** HIGH — Manages OpenCode sessions via HTTP API
- **Risk:** Session mapping (`sessions` dict) must align with `contextId`
- **Memory service integration:** Must pass `context_id` from request
- **Session handling:** Already maps `contextId` → OpenCode session ID
- **Mitigation:** Ensure `context_id` passed to memory service; test session continuity

#### Pi Bridge (`pi-a2a-bridge.py`)
- **Complexity:** LOW — Simple subprocess call
- **Risk:** Minimal; fewest moving parts
- **Memory service integration:** Easiest to modify
- **Session handling:** Generates new UUID if no `contextId`
- **Mitigation:** Reference implementation for other bridges

#### DeepSeek Harness Bridge (`deepseek-a2a-bridge.py`)
- **Complexity:** MEDIUM — Node.js subprocess with preload script
- **Risk:** Hardcoded NVIDIA API key; `DSH_HOME` env dependency
- **Memory service integration:** Straightforward
- **Session handling:** Generates new UUID if no `contextId`
- **Mitigation:** Same pattern as Pi bridge

### 5.3 Migration Sequence (Recommended)

1. **Phase 1:** Add `PROJECT_MEMORY_FILE` constant + modified `load_memory_files()` (file-only mode) to all 4 bridges
2. **Phase 2:** Restart bridges; verify 3-layer file loading works
3. **Phase 3:** Deploy memory service (Stage 1–2) on port 4104
4. **Phase 4:** Add dual-mode logic (service primary, file fallback) to all bridges
5. **Phase 5:** Add service POST for memory updates (replace local file writes)
6. **Phase 6:** Add session memory capture at task boundaries
7. **Phase 7:** Full integration test with all 5 agents

---

## 6. Test Cases to Verify 3-Layer Loading Works

### 6.1 Unit Tests (Per Bridge)

```python
# test_bridge_memory_loading.py
import pytest
import os
import tempfile
from unittest.mock import patch, MagicMock

# Import bridge module (adjust per bridge)
from aider_a2a_bridge import load_memory_files, CENTRAL_MEMORY_FILE, PROJECT_MEMORY_FILE, MEMORY_FILE

class TestMemoryLoading:
    def setup_method(self):
        self.temp_dir = tempfile.mkdtemp()
        # Patch WORKSPACE to temp dir
        self.patcher = patch('aider_a2a_bridge.WORKSPACE', self.temp_dir)
        self.patcher.start()

        # Create test memory files
        os.makedirs(os.path.join(self.temp_dir, "memory"), exist_ok=True)
        with open(os.path.join(self.temp_dir, "ARTHURCORP_TEAM_MEMORY.md"), "w") as f:
            f.write("# Org Memory\nORG_CONTENT")
        with open(os.path.join(self.temp_dir, "PROJECT_MEMORY.md"), "w") as f:
            f.write("# Project Memory\nPROJECT_CONTENT")
        with open(os.path.join(self.temp_dir, "memory", "agent-aider.md"), "w") as f:
            f.write("# Individual Memory\nINDIVIDUAL_CONTENT")

    def teardown_method(self):
        self.patcher.stop()
        import shutil
        shutil.rmtree(self.temp_dir)

    def test_loads_all_three_layers(self):
        result = load_memory_files()
        assert "ORGANISATION MEMORY" in result
        assert "ORG_CONTENT" in result
        assert "PROJECT MEMORY" in result
        assert "PROJECT_CONTENT" in result
        assert "INDIVIDUAL MEMORY" in result
        assert "INDIVIDUAL_CONTENT" in result

    def test_handles_missing_project_memory(self):
        os.remove(os.path.join(self.temp_dir, "PROJECT_MEMORY.md"))
        result = load_memory_files()
        assert "ORGANISATION MEMORY" in result
        assert "PROJECT MEMORY" not in result
        assert "INDIVIDUAL MEMORY" in result

    def test_handles_missing_individual_memory(self):
        os.remove(os.path.join(self.temp_dir, "memory", "agent-aider.md"))
        result = load_memory_files()
        assert "ORGANISATION MEMORY" in result
        assert "PROJECT MEMORY" in result
        assert "INDIVIDUAL MEMORY" not in result

    def test_empty_when_all_missing(self):
        for f in [CENTRAL_MEMORY_FILE, PROJECT_MEMORY_FILE, MEMORY_FILE]:
            if os.path.exists(f):
                os.remove(f)
        result = load_memory_files()
        assert result == ""
```

### 6.2 Integration Tests (A2A Protocol)

```python
# test_a2a_memory_integration.py
import pytest
import requests
import json
import uuid

BRIDGES = {
    "aider": "http://127.0.0.1:4101",
    "opencode": "http://127.0.0.1:4100",
    "pi": "http://127.0.0.1:4102",
    "deepseek": "http://127.0.0.1:4103",
}

def send_task(bridge_url: str, task: str, context_id: str = None):
    """Send A2A task to bridge."""
    payload = {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "params": {
            "message": {
                "messageId": str(uuid.uuid4()),
                "contextId": context_id or str(uuid.uuid4()),
                "role": "ROLE_USER",
                "parts": [{"text": task}]
            }
        }
    }
    response = requests.post(bridge_url, json=payload, timeout=60)
    return response.json()

class TestA2AMemoryIntegration:
    @pytest.mark.parametrize("bridge_name,url", BRIDGES.items())
    def test_bridge_responds(self, bridge_name, url):
        """Verify bridge is reachable."""
        response = requests.get(f"{url}/.well-known/agent-card.json", timeout=5)
        assert response.status_code == 200
        assert response.json()["name"]

    @pytest.mark.parametrize("bridge_name,url", BRIDGES.items())
    def test_memory_loaded_in_response(self, bridge_name, url):
        """Verify all 3 memory layers appear in agent response."""
        # Use a task that forces agent to acknowledge memory
        task = "What is the current ARTHURCORP organisation name and the active project?"
        result = send_task(url, task)

        assert "result" in result
        answer = result["result"]["message"]["parts"][0]["text"]

        # Check for organisation memory content
        assert "ARTHURCORP" in answer, f"{bridge_name}: org memory not loaded"

        # Check for project memory content
        assert "PROJECT ZERO" in answer or "Unified Memory" in answer, \
            f"{bridge_name}: project memory not loaded"

        # Check for individual memory (agent knows its role)
        assert bridge_name.capitalize() in answer or "specialist" in answer.lower(), \
            f"{bridge_name}: individual memory not loaded"

    @pytest.mark.parametrize("bridge_name,url", BRIDGES.items())
    def test_context_id_preserved(self, bridge_name, url):
        """Verify contextId round-trips correctly."""
        test_context = f"test-ctx-{uuid.uuid4().hex[:8]}"
        task = "Echo back the context ID you received."
        result = send_task(url, task, context_id=test_context)

        assert "result" in result
        returned_context = result["result"]["message"]["contextId"]
        assert returned_context == test_context, \
            f"{bridge_name}: contextId not preserved (got {returned_context})"

    @pytest.mark.parametrize("bridge_name,url", BRIDGES.items())
    def test_memory_update_pattern_accepted(self, bridge_name, url):
        """Verify agent can emit memory update blocks."""
        # This test depends on agent behaviour; may need specific prompts
        task = f"""Update your individual memory with a test note.
        Use this exact format:
        <<<MEMORY_UPDATE:agent-{bridge_name}>>>
        TEST NOTE: Memory update test at $(date)
        <<<END_MEMORY_UPDATE>>>"""
        result = send_task(url, task)

        assert "result" in result
        answer = result["result"]["message"]["parts"][0]["text"]
        # Should contain success marker
        assert "updated" in answer.lower() or "success" in answer.lower(), \
            f"{bridge_name}: memory update not processed"
```

### 6.3 Dual-Mode Tests

```python
# test_dual_mode.py
import pytest
from unittest.mock import patch, MagicMock
import urllib.error

class TestDualModeLoading:
    @patch('aider_a2a_bridge.urllib.request.urlopen')
    def test_service_primary_success(self, mock_urlopen):
        """Service responds — file fallback NOT used."""
        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps({
            "org": "SERVICE_ORG",
            "project": "SERVICE_PROJECT",
            "individual": "SERVICE_INDIVIDUAL",
            "session": "SERVICE_SESSION"
        }).encode()
        mock_urlopen.return_value.__enter__.return_value = mock_resp

        result = load_memory_files(context_id="test-ctx")
        assert "SERVICE_ORG" in result
        assert "SERVICE_PROJECT" in result
        assert "SERVICE_INDIVIDUAL" in result
        assert "SERVICE_SESSION" in result

    @patch('aider_a2a_bridge.urllib.request.urlopen')
    def test_service_failure_fallbacks_to_files(self, mock_urlopen):
        """Service fails — file fallback used."""
        mock_urlopen.side_effect = urllib.error.URLError("Connection refused")

        # Files exist from setup
        result = load_memory_files(context_id="test-ctx")
        assert "ORG_CONTENT" in result  # from file
        assert "PROJECT_CONTENT" in result  # from file
        assert "INDIVIDUAL_CONTENT" in result  # from file

    @patch('aider_a2a_bridge.urllib.request.urlopen')
    def test_service_timeout_fallbacks_to_files(self, mock_urlopen):
        """Service times out — file fallback used."""
        import socket
        mock_urlopen.side_effect = socket.timeout("Timeout")

        result = load_memory_files(context_id="test-ctx")
        assert "ORG_CONTENT" in result
```

### 6.4 Session Memory Tests

```python
# test_session_memory.py
import pytest

class TestSessionMemory:
    def test_session_memory_isolated_per_context(self):
        """Different context_ids have separate session memory."""
        ctx1 = "session-1"
        ctx2 = "session-2"

        # Simulate two tasks in different contexts
        capture_session_memory(ctx1, "Task A", "Response A")
        capture_session_memory(ctx2, "Task B", "Response B")

        # Query service for each context
        session1 = query_session_memory(ctx1)
        session2 = query_session_memory(ctx2)

        assert "Task A" in session1
        assert "Task B" not in session1
        assert "Task B" in session2
        assert "Task A" not in session2

    def test_session_memory_persists_across_tasks(self):
        """Same context_id accumulates session history."""
        ctx = "persistent-session"

        capture_session_memory(ctx, "Task 1", "Response 1")
        capture_session_memory(ctx, "Task 2", "Response 2")

        session = query_session_memory(ctx)
        assert "Task 1" in session
        assert "Task 2" in session
        assert session.count("Task") == 2
```

### 6.5 End-to-End Test Scenario

```bash
#!/bin/bash
# test_full_d2_migration.sh
# Run after all bridges updated and memory service deployed

set -e

echo "=== D2 Migration Verification ==="

# 1. Verify all bridges running
for port in 4100 4101 4102 4103; do
    curl -sf "http://127.0.0.1:$port/.well-known/agent-card.json" >/dev/null \
        && echo "✓ Bridge on $port responding" \
        || { echo "✗ Bridge on $port DOWN"; exit 1; }
done

# 2. Verify memory service running
curl -sf "http://127.0.0.1:4104/health" >/dev/null \
    && echo "✓ Memory service responding" \
    || { echo "✗ Memory service DOWN"; exit 1; }

# 3. Test each bridge loads 3 layers
for bridge in aider opencode pi deepseek; do
    port=$(grep -E "^PORT = " ${bridge}-a2a-bridge.py | cut -d' ' -f3)
    response=$(curl -s -X POST "http://127.0.0.1:$port" \
        -H "Content-Type: application/json" \
        -d '{"jsonrpc":"2.0","id":"test","params":{"message":{"messageId":"1","contextId":"test-ctx","role":"ROLE_USER","parts":[{"text":"What is ARTHURCORP and what is the current project?"}]}}}')

    echo "$response" | grep -q "ARTHURCORP" || { echo "✗ $bridge: org memory missing"; exit 1; }
    echo "$response" | grep -q "PROJECT ZERO\|Unified Memory" || { echo "✗ $bridge: project memory missing"; exit 1; }
    echo "✓ $bridge loads all 3 layers"
done

# 4. Test contextId preservation
ctx="e2e-test-$(date +%s)"
response=$(curl -s -X POST "http://127.0.0.1:4101" \
    -H "Content-Type: application/json" \
    -d "{\"jsonrpc\":\"2.0\",\"id\":\"test\",\"params\":{\"message\":{\"messageId\":\"1\",\"contextId\":\"$ctx\",\"role\":\"ROLE_USER\",\"parts\":[{\"text\":\"Echo context\"}]}}}")
echo "$response" | grep -q "\"contextId\":\"$ctx\"" || { echo "✗ Context ID not preserved"; exit 1; }
echo "✓ Context ID preserved"

# 5. Test memory update via service
response=$(curl -s -X POST "http://127.0.0.1:4101" \
    -H "Content-Type: application/json" \
    -d '{"jsonrpc":"2.0","id":"test","params":{"message":{"messageId":"1","contextId":"update-test","role":"ROLE_USER","parts":[{"text":"<<<MEMORY_UPDATE:agent-aider>>>TEST UPDATE<<<END_MEMORY_UPDATE>>>"}]}}}')
echo "$response" | grep -qi "updated\|success" || { echo "✗ Memory update failed"; exit 1; }
echo "✓ Memory update via service works"

echo "=== ALL TESTS PASSED ==="
```

---

## 7. Implementation Checklist for Pi (Stage 3)

### Phase 1: File-Only 3-Layer Loading (Immediate)
- [ ] Add `PROJECT_MEMORY_FILE` constant to all 4 bridges
- [ ] Modify `load_memory_files()` to load 3 layers with section headers
- [ ] Restart all bridges via `start-workshop.sh`
- [ ] Run integration tests (Section 6.2) to verify 3-layer loading

### Phase 2: Memory Service Integration (After Stage 1–2 Complete)
- [ ] Add `MEMORY_SERVICE_URL` environment variable / constant
- [ ] Implement dual-mode `load_memory_files()` with service primary
- [ ] Implement `submit_memory_update()` for service POST
- [ ] Modify `extract_and_apply_memory_updates()` to use service
- [ ] Add `context_id` parameter propagation

### Phase 3: Session Memory (After Phase 2)
- [ ] Add session memory capture at task boundaries
- [ ] Verify session isolation per `context_id`
- [ ] Test cross-task session accumulation

### Phase 4: Verification
- [ ] Run full test suite (Sections 6.1–6.5)
- [ ] Document any bridge-specific issues
- [ ] Report to Hermes for Stage 4 planning

---

## 8. References

- `PROJECT_MEMORY.md` — Active project state, decisions D1–D8, implementation phasing
- `ARTHURCORP_TEAM_MEMORY.md` — Organisation memory (central)
- `memory/agent-*.md` — Individual agent memories (5 files)
- `start-workshop.sh` — Bridge startup script
- Architecture Review (DeepSeek Harness, Task 22) — Contradictions C1–C5, Risks R1–R6

---

**Document Status:** ✅ COMPLETE — Ready for Pi's Stage 3 bridge integration work.