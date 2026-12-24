# INTEGRATION REVIEW — PROJECT LIFELINE Stage 5
## Independent Review of LIFELINE Workshop Integration

**Date:** 2026-12-15  
**Reviewer:** DeepSeek Harness (Reasoning & Specialist Development Agent)  
**Status:** Independent Architecture Review  
**Scope:** Review of LIFELINE supervisor integration with all four ARTHURCORP A2A bridges (OpenCode, Aider, Pi, DeepSeek Harness) and Hermes orchestrator

---

## EXECUTIVE SUMMARY

The LIFELINE supervisor (`supervisor.py` + Stage 2-4 modules) provides a **solid foundation** for rate-limit resilience and task protection. However, the **workshop integration layer (Stage 5)** — connecting bridges to the supervisor's rate-limit detection, checkpointing, and fallback routing — **has significant gaps** that must be addressed before the system is production-ready.

### Overall Assessment

| Integration Aspect | Status | Risk Level |
|-------------------|--------|------------|
| Supervisor core (Stage 1) | ✅ Complete | Low |
| Rate-limit detection (Stage 2) | ✅ Complete | Low |
| Circuit breaker / retry / recovery (Stage 2) | ✅ Complete | Low |
| Fallback routing (Stage 4) | ✅ Complete | Low |
| **Bridge → Supervisor integration (Stage 5)** | ❌ **Not Implemented** | **CRITICAL** |
| Control Centre dashboard (Stage 6) | ❌ Not Implemented | High |
| E2E failure testing (Stage 7) | ❌ Not Implemented | High |

---

## 1. INTEGRATION REQUIREMENTS ANALYSIS

Per `delegate_stages57.py`, Stage 5 requires each bridge to implement:

### 1.1 OpenCode Bridge Integration (`opencode_lifeline_integration.py`)
**Required:**
- Catch 429/503 from OpenCode server (port 4096) → return structured JSON-RPC error (code -32001) instead of HTTP 500
- Add checkpoint before significant work via LIFELINE `/v1/tasks/<id>/checkpoint`
- Preserve task state when provider rate-limits

### 1.2 Aider Bridge Integration (`aider_lifeline_integration.py`)
**Required:**
- Transaction safety around Aider edits
- Checkpoint before significant file modifications via LIFELINE task queue
- Idempotent retries — never repeat destructive operations without manual approval
- Preserve task state on provider failure

### 1.3 Pi Bridge Integration (`pi_lifeline_integration.py`)
**Required:**
- Bridge health monitoring integrated with launcher
- Add LIFELINE health check to `start-workshop.sh`
- Android/proot compatibility verification for supervisor
- Degraded mode UI indicator in launcher

### 1.4 DeepSeek Harness Bridge Integration
**Required:** (Not explicitly listed but implied)
- Same rate-limit detection and structured error responses
- Checkpoint integration
- Fallback awareness

---

## 2. CURRENT BRIDGE STATE ANALYSIS

From `docs/current-a2a-integrations.md`, all four bridges share a **common architecture** but have critical differences:

| Aspect | OpenCode (4100) | Aider (4101) | Pi (4102) | DeepSeek (4103) |
|--------|-----------------|--------------|-----------|-----------------|
| **Invocation** | HTTP API to server | Subprocess (CLI) | Subprocess (CLI) | Subprocess (Node.js) |
| **Session Persistence** | Yes (server-side) | No | No | No |
| **Error Handling** | Returns -32000 for all errors | Returns -32000 for all errors | Returns -32000 for all errors | Returns -32000 for all errors |
| **Provider Rate-Limit Awareness** | ❌ None | ❌ None | ❌ None | ❌ None |
| **Checkpointing** | ❌ None | ❌ None | ❌ None | ❌ None |
| **Fallback Awareness** | ❌ None | ❌ None | ❌ None | ❌ None |
| **Structured 429/503 Errors** | ❌ Returns 500 | ❌ Returns 500 | ❌ Returns 500 | ❌ Returns 500 |

### Critical Finding
**None of the four bridges currently implement any LIFELINE integration.** All bridges:
1. Return generic `-32000` (Server Error) for ALL failures including 429/503
2. Have no concept of task checkpointing
3. Do not report rate-limit events to supervisor
4. Do not participate in fallback routing
5. Have no degraded mode awareness

---

## 3. INTEGRATION DESIGN GAPS

### 3.1 Gap 1: Bridge-Level Rate-Limit Detection (CRITICAL)

**Current State:** Bridges invoke underlying agents (OpenCode server, Aider CLI, Pi CLI, DSH) and catch ALL exceptions as generic errors.

**Required State:** Bridges must:
1. Detect when underlying provider returns 429/503/403
2. Call supervisor `/v1/providers/{id}/rate-limit-event` 
3. Return structured JSON-RPC error with code `-32001` (Rate Limited) per API contract
4. Include `retry_after_seconds` in error for client-side backoff

**Implementation Pattern Needed (all bridges):**
```python
# In bridge do_POST:
try:
    response = invoke_agent(prompt)
except subprocess.CalledProcessError as e:
    # Parse stderr/stdout for 429/503/403 indicators
    if "429" in e.stderr or "rate limit" in e.stderr.lower():
        # Report to supervisor
        report_rate_limit_event(provider_id, model, agent_id, 429, ...)
        # Return structured error
        return send_json({
            "jsonrpc": "2.0", "id": request_id,
            "error": {"code": -32001, "message": "Provider rate limited",
                      "data": {"retry_after_seconds": 60, "provider": "nvidia"}}
        }, 429)
    # ... other error handling
```

**Single Point of Failure:** If bridge doesn't detect rate-limit, supervisor never knows, task queue doesn't pause, fallback never triggers.

### 3.2 Gap 2: Task Checkpointing Integration (CRITICAL)

**Current State:** Bridges have no checkpointing mechanism. Task state exists only in agent's memory (OpenCode server-side session) or is completely lost (single-shot bridges).

**Required State:** Bridges must:
1. Accept `task_id` in delegated task payload
2. Call `/v1/tasks/{task_id}/checkpoint` at meaningful progress points
3. Include `files_modified`, `pending_actions`, and structured `checkpoint` data
4. On rate-limit: call `/v1/tasks/{task_id}/fail` with `preserve_checkpoint=true`

**OpenCode Specific:** Can leverage server-side sessions — checkpoint before each major step.
**Aider/Pi/DSH Specific:** Must checkpoint before each file edit batch; use idempotency keys.

### 3.3 Gap 3: Fallback Routing Awareness (HIGH)

**Current State:** Bridges have zero awareness of fallback providers. When primary fails, they just error.

**Required State:** Bridges should:
1. Accept `fallback_provider`/`fallback_model` in task payload (from Hermes via supervisor)
2. If fallback specified, configure underlying agent to use fallback
3. Report fallback outcome to supervisor `/v1/fallback/decision`

**Design Decision Needed:** Does fallback routing happen at Hermes level (Hermes tells bridge which provider) or bridge level (bridge asks supervisor)? Current supervisor API suggests bridge-level: `/v1/fallback/route` takes task params and returns decision.

### 3.4 Gap 4: Degraded Mode Awareness (HIGH)

**Current State:** Bridges don't know about supervisor degraded mode. They keep trying providers that are marked unavailable.

**Required State:** Bridges should:
1. Check `/v1/degraded-mode` or `/v1/status` before attempting inference
2. If degraded mode: return structured error immediately, don't hammer providers
3. Support local-only operations (file reads, analysis, planning) in degraded mode

### 3.5 Gap 5: Health Check Integration (MEDIUM)

**Current State:** Supervisor's `ProcessMonitor` checks bridges via `/.well-known/agent-card.json` but this only confirms bridge process is alive, NOT that inference is available.

**Required State:** Bridge health endpoint should report:
- Bridge process status
- Underlying agent status (OpenCode server, Aider/Pi/DSH availability)
- Current provider health (from supervisor cooldown API)
- Inference capability: `available|rate_limited|quota_exhausted|degraded`

---

## 4. SINGLE POINTS OF FAILURE IN INTEGRATION DESIGN

| SPOF | Location | Impact | Mitigation |
|------|----------|--------|------------|
| **Bridge doesn't detect 429** | All 4 bridges | Supervisor unaware, tasks queue but never pause, fallback never triggers | Mandatory rate-limit detection in bridge base class |
| **Bridge crashes mid-task** | Aider/Pi/DSH (single-shot) | Work lost, no checkpoint | Checkpoint before every destructive operation |
| **OpenCode session lost** | OpenCode bridge | If OpenCode server restarts, session/context lost | Persist task context in supervisor, not just OpenCode |
| **Supervisor down** | All bridges | Bridges can't report rate-limit, can't get fallback decisions | Bridges cache cooldown locally; fail gracefully |
| **Hermes doesn't pass task_id** | Hermes → Bridge delegation | Supervisor can't track task, no checkpoint/recovery | Enforce `task_id` in all delegated tasks |
| **No idempotency keys** | Hermes → Bridge | Retries create duplicate tasks | Require `idempotency_key` in all task submissions |
| **Fallback decision not communicated** | Supervisor → Bridge | Bridge uses wrong provider/model | Bridge must accept fallback params in task payload |

---

## 5. AGENT-SPECIFIC INTEGRATION REVIEWS

### 5.1 OpenCode Bridge (Port 4100) — **Highest Priority**

**Strengths:**
- Persistent server-side sessions (OpenCode server on 4096)
- Can checkpoint naturally at session boundaries
- HTTP API allows structured error parsing

**Critical Gaps:**
1. **No 429/503 parsing** from OpenCode server responses
2. **No supervisor API calls** for rate-limit reporting
3. **No checkpointing** via `/v1/tasks/{id}/checkpoint`
4. **No fallback model switching** — OpenCode server config is static

**Required Changes to `opencode-a2a-bridge.py`:**
```python
# 1. Add task_id to request parsing
# 2. Add rate-limit detection in OpenCode response parsing
# 3. Add checkpoint() method calling supervisor API
# 4. Add fallback model support (may require OpenCode server config change)
# 5. Return -32001 for rate-limit errors with retry_after
```

**Risk:** OpenCode server (4096) is a separate process. If it crashes, bridge loses all session state. Supervisor task tracking becomes source of truth.

### 5.2 Aider Bridge (Port 4101) — **High Priority**

**Strengths:**
- Git-native, natural checkpointing via commits
- Idempotent by design (git operations)

**Critical Gaps:**
1. **Single-shot subprocess** — no session persistence
2. **Hardcoded paths** (Termux-specific) — fragile
3. **No rate-limit detection** in Aider output
4. **No checkpoint API calls** — relies on git commits only

**Required Changes to `aider-a2a-bridge.py`:**
```python
# 1. Parse Aider stderr for 429/503/403 patterns
# 2. Call supervisor rate-limit-event API on detection
# 3. Call checkpoint API before major git operations
# 4. Use idempotency_key for duplicate prevention
# 5. Support fallback model via --model flag
```

**Risk:** Aider subprocess timeout (900s) may kill long tasks mid-operation. Checkpointing must be granular.

### 5.3 Pi Bridge (Port 4102) — **Medium Priority**

**Strengths:**
- Lightweight, fast invocation
- Simple subprocess model

**Critical Gaps:**
1. **Single-shot subprocess** — no persistence
2. **No rate-limit detection** in Pi output
3. **Hardcoded model/provider** — not configurable per request
4. **No checkpointing** mechanism

**Required Changes to `pi-a2a-bridge.py`:**
```python
# 1. Make model/provider configurable via task payload
# 2. Parse Pi stderr for rate-limit indicators
# 3. Call supervisor APIs for rate-limit reporting
# 4. Support checkpointing for multi-step tasks
# 5. Add degraded mode check before invocation
```

**Risk:** Pi has no git, no debugger, no LSP — limited to simple tasks. Checkpointing less critical but still needed for task recovery.

### 5.4 DeepSeek Harness Bridge (Port 4103) — **Medium Priority**

**Strengths:**
- Node.js-based, can implement complex logic in bridge
- Headless mode designed for automation

**Critical Gaps:**
1. **Hardcoded API key** — SECURITY CRITICAL
2. **Single-shot subprocess** — no persistence
3. **No rate-limit detection** in DSH output
4. **No checkpointing**

**Required Changes to `deepseek-a2a-bridge.py`:**
```python
# 1. REMOVE hardcoded API key → use env var
# 2. Parse DSH output for rate-limit indicators
# 3. Call supervisor APIs
# 4. Support checkpointing
# 5. Support fallback model switching
```

**Risk:** Hardcoded secret must be fixed before any production use.

---

## 6. HERMES ORCHESTRATOR INTEGRATION GAPS

Hermes is the central delegator but **current delegation scripts (`delegate_stage4.py`, `delegate_stages57.py`)** show:

### Missing from Hermes → Bridge Delegation:
1. **No `task_id` passed** — supervisor can't track tasks
2. **No `idempotency_key`** — retries create duplicates
3. **No `required_capabilities`** — fallback router can't match
4. **No `fallback_provider`/`fallback_model`** — bridges don't know about fallbacks
5. **No checkpoint expectations** — bridges don't know to checkpoint

### Required Hermes Changes:
```python
# In Hermes delegation logic:
task_id = str(uuid.uuid4())
idempotency_key = f"{project_id}-{task_description[:50]}-{date}"

# Create task in supervisor FIRST
supervisor_task = supervisor.enqueue_task(
    agent_id=agent_id,
    project_id=project_id,
    description=task_description,
    payload={...},
    idempotency_key=idempotency_key
)

# Delegate to bridge WITH task context
bridge_payload = {
    "task_id": task_id,
    "idempotency_key": idempotency_key,
    "required_capabilities": ["coding", "reasoning"],
    "fallback_provider": None,  # Filled by supervisor if needed
    "fallback_model": None,
    "prompt": full_prompt_with_memory
}
```

---

## 7. INTEGRATION TESTING REQUIREMENTS

### 7.1 Unit Tests Needed (Per Bridge)
- [ ] Rate-limit detection: 429, 503, 403 in agent output
- [ ] Structured error response: code -32001 with retry_after
- [ ] Checkpoint API call: correct payload format
- [ ] Fallback model configuration: agent invoked with correct model
- [ ] Degraded mode check: returns error without invoking agent

### 7.2 Integration Tests Needed (Cross-Component)
- [ ] Bridge → Supervisor rate-limit event flow
- [ ] Supervisor cooldown → Bridge respects cooldown (doesn't hammer)
- [ ] Task checkpoint → Supervisor stores → Recovery resumes from checkpoint
- [ ] Fallback routing: Supervisor decision → Bridge uses fallback
- [ ] Degraded mode: Supervisor sets → Bridges return immediate error
- [ ] Supervisor restart: Unfinished tasks reconciled → Bridges recover

### 7.3 Chaos Tests Needed
- [ ] Kill bridge mid-task → Verify checkpoint recovery
- [ ] Kill supervisor mid-retry → Verify reconciliation on restart
- [ ] Simulate 429 storm → Verify circuit breakers trip, no thundering herd
- [ ] Network partition bridge↔supervisor → Verify local queue/fallback

---

## 8. RECOMMENDED IMPLEMENTATION SEQUENCE

### Phase 1: Foundation (Week 1)
1. **Create shared bridge base class** with:
   - Supervisor API client (rate-limit reporting, checkpoint, task status)
   - Rate-limit detection utility (parse 429/503/403 from agent output)
   - Structured error responses (-32001, -32002, -32003)
   - Idempotency key handling

2. **Fix DeepSeek hardcoded API key** — Security blocker

### Phase 2: Bridge Integration (Week 1-2)
3. **OpenCode bridge** — Highest impact (primary developer)
4. **Aider bridge** — Critical for git/refactoring tasks
5. **Pi bridge** — Lightweight tasks
6. **DeepSeek bridge** — Reasoning tasks

### Phase 3: Hermes Integration (Week 2)
7. **Update Hermes delegation** to:
   - Create supervisor task first
   - Pass task_id, idempotency_key, capabilities
   - Handle fallback decisions from supervisor

### Phase 4: Validation (Week 2-3)
8. **Integration tests** for all flows
9. **Chaos engineering** tests
10. **Stage 6 Control Centre** dashboard
11. **Stage 7 E2E failure testing**

---

## 9. SPECIFIC IMPROVEMENT SUGGESTIONS

### 9.1 Supervisor API Enhancements
1. **Add `/v1/bridges/{id}/health`** — Bridge-specific health with inference status
2. **Add `/v1/tasks/{id}/heartbeat`** — Agent heartbeats for stale detection
3. **Add WebSocket `/v1/events`** — Real-time updates for Control Centre
4. **Add `/v1/fallback/decide`** — Synchronous fallback decision for bridges

### 9.2 Bridge Architecture
1. **Extract common bridge logic** to `bridge_base.py`:
   ```python
   class LifelineBridgeBase:
       def __init__(self, agent_id, supervisor_url="http://127.0.0.1:4104"):
           self.supervisor = SupervisorClient(supervisor_url)
           self.agent_id = agent_id
       
       def report_rate_limit(self, model, http_status, ...): ...
       def checkpoint(self, task_id, ...): ...
       def fail_task(self, task_id, ...): ...
       def get_fallback_decision(self, task_id, ...): ...
   ```

2. **Add request validation** — Pydantic models for all bridge inputs

3. **Add structured logging** — JSON logs with correlation IDs

### 9.3 Task Lifecycle
1. **Enforce minimum checkpoint interval** — Fail task if >5min without checkpoint
2. **Add task deadline** — Auto-fail if exceeds max execution time
3. **Add destructive operation flag** — Require manual approval for write/delete

---

## 10. CONCLUSION

The LIFELINE supervisor core is **architecturally sound** with proper persistence, state management, and fallback routing. However, **the workshop integration layer (Stage 5) is entirely missing** — none of the four bridges connect to the supervisor's rate-limit detection, checkpointing, or fallback systems.

**Critical Path to Production:**
1. **Implement shared bridge base class** with LIFELINE client (Week 1)
2. **Integrate all 4 bridges** with rate-limit detection, checkpointing, fallback awareness (Week 1-2)
3. **Update Hermes delegation** to use supervisor task queue (Week 2)
4. **Run integration + chaos tests** (Week 2-3)

**Without Stage 5 integration, the supervisor is a passive observer** — it records rate-limit events only if bridges report them (they don't), tracks tasks only if Hermes creates them (it doesn't), and triggers fallbacks only if bridges ask (they can't).

**Recommendation:** Prioritize Stage 5 bridge integration before Stage 6 (dashboard) or Stage 7 (testing). The dashboard will show green status while inference is silently failing.

---

*End of Integration Review*

---

## APPENDIX: INTEGRATION CHECKLIST

### Per Bridge (OpenCode, Aider, Pi, DeepSeek)
- [ ] Inherit from `LifelineBridgeBase`
- [ ] Detect 429/503/403 in agent output
- [ ] Call `supervisor.report_rate_limit()` on detection
- [ ] Return JSON-RPC error code -32001 with `retry_after_seconds`
- [ ] Accept `task_id` and `idempotency_key` in request
- [ ] Call `supervisor.checkpoint()` at meaningful progress points
- [ ] Call `supervisor.fail_task(preserve_checkpoint=True)` on rate-limit
- [ ] Accept `fallback_provider`/`fallback_model` in task payload
- [ ] Configure agent to use fallback when specified
- [ ] Check `supervisor.get_degraded_mode()` before inference
- [ ] Return structured error if degraded mode active

### Hermes
- [ ] Create supervisor task via `/v1/tasks` before delegating
- [ ] Pass `task_id`, `idempotency_key`, `required_capabilities`
- [ ] Handle fallback decision from supervisor response
- [ ] Retry with fallback provider/model when instructed

### Supervisor
- [ ] Add bridge-specific health endpoint
- [ ] Add task heartbeat endpoint
- [ ] Add WebSocket for real-time events
- [ ] Document all integration APIs for bridge developers