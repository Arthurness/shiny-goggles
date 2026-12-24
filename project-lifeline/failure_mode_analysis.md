# FAILURE MODE ANALYSIS — PROJECT LIFELINE Stage 2
## Rate-Limit Resilience Failure Modes & Mitigations

**Date:** 2026-12-15  
**Analyst:** DeepSeek Harness (Reasoning & Specialist Development Agent)  
**Scope:** Analysis of failure scenarios for NVIDIA rate-limiting, supervisor restarts, bridge crashes, and cascading failures

---

## EXECUTIVE SUMMARY

This analysis examines four primary failure scenarios and their cascading effects on the ARTHURCORP five-agent organisation. Each scenario is evaluated for detection, impact, recovery time, and mitigation strategies.

**Key Finding:** The current Stage 1 architecture handles single-component failures adequately but has **significant gaps in extended outage scenarios** and **cascading failure detection**.

---

## 1. EXTENDED NVIDIA RATE-LIMIT OUTAGE

### 1.1 Scenario
NVIDIA API returns HTTP 429 for an extended period (hours to days) due to:
- Organisational quota exhausted
- NVIDIA platform incident
- IP-based rate limiting
- Model-specific quota depletion

### 1.2 Current Behaviour (Stage 1)
```
Timeline:
T+0s     First 429 received → ProviderManager.record_rate_limit_event()
         Provider health = "rate_limited", cooldown_until = now + Retry-After
         Incident recorded (severity: "warning")
T+cooldown  Supervisor health check probes NVIDIA → 429 again
         Cooldown extended, incident severity may escalate
T+∞       All 5 agents unable to perform inference
         Tasks queue up in TaskQueue with status="queued"
         Degraded mode NOT automatically triggered (requires all providers unavailable)
         Control Centre shows bridges "reachable" but inference dead
```

### 1.3 Failure Modes

| Failure Mode | Detection | Impact | Recovery |
|--------------|-----------|--------|----------|
| **Quota exhausted (403)** | `is_quota_exhausted=True` → health="quota_exhausted" | Critical — no recovery until quota resets (typically 24h) | Manual: add fallback provider or wait |
| **Extended throttling (429)** | Repeated 429s, cooldown repeatedly extended | High — all inference blocked | Automatic when provider recovers |
| **Model-specific limit** | NOT DETECTED — provider-level only | Medium — other models may work | Not handled |
| **Silent degradation** | 500 from bridges, no 429 at supervisor | High — supervisor unaware | Bridge-level detection needed |

### 1.4 Cascading Effects

1. **Task Queue Backlog**
   - Tasks accumulate in `queued` status
   - No automatic pause → agents may still pull tasks and fail
   - Memory: `TaskQueue` has no "paused" status

2. **Bridge Error Storm**
   - All 4 bridges hammer NVIDIA endpoint
   - Each failure → 500 to Hermes → Hermes may retry
   - Exponential increase in failed requests

3. **Control Centre Blindness**
   - Dashboard shows "reachable" bridges
   - No inference capability indicator
   - Arthur sees green status but no work completes

4. **Hermes Orchestration Failure**
   - Hermes delegates tasks → bridges return errors
   - No fallback routing in Hermes config
   - Manual intervention required

### 1.5 Mitigations (Stage 2+)

| Mitigation | Stage | Implementation |
|------------|-------|----------------|
| Circuit breaker at bridge level | 2 | Fast-fail before hitting NVIDIA |
| Background recovery polling | 2 | `recovery_detector.py` probes provider |
| Fallback provider registration | 3 | Register Ollama/local models in provider registry |
| Automatic degraded mode | 2+ | Trigger when all providers unhealthy |
| Task queue pause on rate-limit | 2 | New status: `paused_rate_limited` |
| Bridge-level rate-limit detection | 2 | `bridge_rate_limit_monitor.py` (Pi task) |
| Quota budget tracking | 3 | Track usage vs quota, alert at 80% |

---

## 2. SUPERVISOR RESTART MID-RETRY

### 2.1 Scenario
Supervisor process crashes or is restarted while:
- Tasks are in `running` or `checkpointed` state
- Provider cooldown active
- Retry scheduler waiting for backoff

### 2.2 Current Behaviour (Stage 1)

**On Startup (`_reconcile_unfinished_tasks` — not yet implemented in supervisor.py but designed):**
```python
# Expected reconciliation logic:
1. Find tasks with status IN ('running', 'checkpointed', 'awaiting_recovery')
2. For each task:
   - If running > threshold (e.g., 10 min): mark failed, queue for recovery
   - If checkpointed: keep checkpoint, status → queued
   - If awaiting_recovery: keep status
3. Reset provider cooldowns? NO — cooldowns persist in DB
4. Reset circuit breakers? N/A — not implemented
```

### 2.3 Failure Modes

| Failure Mode | Current Handling | Gap |
|--------------|------------------|-----|
| **Task in `running`** | `_reconcile_unfinished_tasks` should detect stale `started_at` | Not implemented; tasks may stay `running` forever |
| **Task in `checkpointed`** | Checkpoint preserved, can resume | ✅ Handled by schema |
| **Provider cooldown** | Persists in DB (cooldown_until) | ✅ Survives restart |
| **Retry state** | `retry_count` in tasks table | ✅ Survives restart |
| **Circuit breaker state** | N/A — not implemented | Will need persistence in Stage 2 |
| **In-flight HTTP requests** | Lost — bridges get connection error | Bridges must handle supervisor unavailable |

### 2.4 Recovery Time Analysis

| Component | Recovery Time | Notes |
|-----------|---------------|-------|
| Supervisor process | ~2-5s | `start-supervisor.sh` → DB init → HTTP server |
| DB connection | <100ms | WAL mode, no locks |
| Provider cooldowns | 0s | Read from DB |
| Task reconciliation | ~100-500ms | Depends on queue size |
| Bridge reconnection | ~1-10s | Bridges poll supervisor; implement retry |

### 2.5 Mitigations

1. **Implement `_reconcile_unfinished_tasks()`** — Critical for Stage 2
2. **Persist circuit breaker state** — Add `circuit_breaker_state` table
3. **Bridge resilience** — Bridges should queue requests locally when supervisor down
4. **Idempotency keys** — Already in TaskQueue; ensures safe retry
5. **Supervisor health endpoint** — `/health` for orchestration monitoring

---

## 3. BRIDGE CRASH DURING RATE-LIMIT EVENT

### 3.1 Scenario
One or more A2A bridges crash while:
- Processing a task that hit rate limit
- Supervisor returned cooldown status
- Task in progress with partial checkpoint

### 3.2 Bridge Crash Scenarios

| Bridge | Session Type | Crash Impact |
|--------|--------------|--------------|
| **OpenCode (4100)** | Persistent (server-side) | Server survives bridge crash; task context preserved |
| **Aider (4101)** | Single-shot subprocess | Task state lost; no checkpoint |
| **Pi (4102)** | Single-shot subprocess | Task state lost; no checkpoint |
| **DeepSeek (4103)** | Single-shot subprocess | Task state lost; no checkpoint |

### 3.3 Current Behaviour

1. **Task in Supervisor Queue:** Status remains `running` or `checkpointed`
2. **Bridge Restart:** `start-workshop.sh` restarts bridge; new process
3. **Task Recovery:** 
   - If checkpointed: `recover_task()` → resume from checkpoint
   - If running (no checkpoint): `_reconcile_unfinished_tasks` → mark failed → recover
4. **Rate-Limit State:** Unaffected — stored in supervisor DB

### 3.4 Failure Modes

| Failure Mode | Impact | Current Mitigation |
|--------------|--------|-------------------|
| **OpenCode bridge crash** | Low — server preserves session | ✅ Checkpoint not needed for continuity |
| **Aider/Pi/DSH bridge crash** | High — single-shot, no persistence | ❌ No checkpoint → work lost |
| **Bridge crashes mid-checkpoint** | Medium — partial checkpoint | Optimistic locking prevents corruption |
| **Supervisor unreachable during crash** | Bridge returns 500 to Hermes | Bridge should queue locally |

### 3.5 Cascading Effects

1. **Hermes Retry Storm**
   - Hermes delegates to bridge → 500 → Hermes may retry immediately
   - No circuit breaker at Hermes level
   - Amplifies load on remaining bridges

2. **Task Duplication Risk**
   - If Hermes retries with same idempotency key: safe (TaskQueue handles)
   - If Hermes retries WITHOUT idempotency key: duplicate task created

3. **False Recovery Signals**
   - Bridge restarts, reports "reachable"
   - Supervisor sees bridge up, but task actually lost
   - Dashboard shows healthy but work missing

### 3.6 Mitigations (Stage 2+)

| Mitigation | Stage | Implementation |
|------------|-------|----------------|
| Mandatory checkpointing | 2 | Enforce checkpoint every N minutes; fail task if stale |
| Bridge local queue | 2 | Bridges persist pending requests to local SQLite |
| Hermes circuit breaker | 3 | Hermes tracks bridge health, stops delegating to failing bridges |
| Task heartbeat | 2 | Agents send heartbeat; supervisor detects stalled tasks |
| Idempotency enforcement | 2 | Require idempotency_key for all task submissions |

---

## 4. CASCADING FAILURE SCENARIOS

### 4.1 Scenario A: Rate Limit → Bridge Overload → Supervisor Overload

```
1. NVIDIA returns 429
2. All 4 bridges receive 429 from their providers
3. Bridges return 500 to Hermes
4. Hermes retries (no backoff) → more 429s
4. Supervisor receives rate-limit events from all bridges
5. Supervisor DB writes spike (rate_limit_events, incidents)
6. Supervisor health checks timeout (DB locked)
6. Control Centre polls supervisor → timeout
7. All dashboards show errors
8. Manual intervention required
```

**Mitigation:**
- Circuit breakers at bridge level (stop hammering)
- Async DB writes (queue events, batch insert)
- Rate-limit event sampling (not every 429 needs full record)
- Supervisor `/health` independent of DB

### 4.2 Scenario B: Partial Provider Recovery → Thundering Herd

```
1. NVIDIA rate limit clears
2. All 5 agents simultaneously detect recovery
3. All 5 agents send requests simultaneously
4. NVIDIA overwhelmed → immediate 429 again
5. Cycle repeats
```

**Mitigation:**
- Jittered backoff in retry_scheduler (Stage 2)
- Staggered recovery: supervisor coordinates, not all agents at once
- Half-open circuit breaker: allow limited probe requests

### 4.3 Scenario C: Supervisor Down + Rate Limit + Bridge Restart

```
1. Supervisor crashes (OOM, bug, etc.)
2. NVIDIA rate-limited (cooldown active in DB)
3. Bridges restart (supervisor down)
4. Bridges can't report rate-limit events
5. Bridges can't get cooldown status
6. Bridges may hammer NVIDIA directly
7. Supervisor restarts
8. DB shows old cooldown (may be expired)
9. Supervisor probes NVIDIA → 429
10. Cooldown reset, cycle continues
```

**Mitigation:**
- Bridges cache cooldown locally (file-based fallback)
- Supervisor startup: verify cooldown still valid before trusting
- Bridges fail gracefully when supervisor unreachable

### 4.4 Scenario D: Quota Exhausted + No Fallback + Deadline Missed

```
1. NVIDIA quota exhausted (403, is_quota_exhausted=True)
2. Supervisor marks provider "quota_exhausted"
3. No fallback providers registered
4. All tasks queue up
5. Project deadlines missed
6. Arthur manually adds fallback provider
7. Fallback registration requires supervisor restart? No — API exists
8. Tasks recover, but hours lost
```

**Mitigation:**
- Pre-register fallback providers (Ollama, local)
- Automatic degraded mode with local-only operations
- Alert on quota exhaustion (Control Centre + notification)
- Budget monitoring: alert at 80% quota usage

---

## 5. FAILURE MODE SUMMARY TABLE

| Scenario | Likelihood | Impact | Detection Time | Recovery Time | Stage 2 Mitigation |
|----------|------------|--------|----------------|---------------|-------------------|
| Extended NVIDIA 429 | HIGH | CRITICAL | Seconds (first 429) | Hours (quota) / Minutes (throttle) | Circuit breaker, fallback, degraded mode |
| Supervisor restart mid-retry | MEDIUM | HIGH | Immediate (process down) | Seconds | Reconciliation, persisted circuit breaker |
| Bridge crash during rate-limit | MEDIUM | HIGH (Aider/Pi/DSH) | Seconds (bridge down) | Seconds (restart) + task recovery | Mandatory checkpointing, local queue |
| Cascading: Rate limit → overload | MEDIUM | CRITICAL | Seconds | Minutes-Hours | Circuit breaker, async writes, sampling |
| Thundering herd on recovery | HIGH | HIGH | Immediate | Minutes | Jittered backoff, staggered recovery |
| Quota exhausted, no fallback | LOW | CRITICAL | Minutes (first 403) | Hours-Days | Pre-register fallbacks, budget alerts |

---

## 6. RECOMMENDED RESILIENCE PATTERNS

### 6.1 Circuit Breaker Pattern (Required Stage 2)
```
CLOSED (normal) → [3 consecutive 429/503] → OPEN (reject fast)
OPEN → [cooldown expired] → HALF_OPEN (allow N probe requests)
HALF_OPEN → [success] → CLOSED
HALF_OPEN → [failure] → OPEN
```

### 6.2 Bulkhead Pattern
- Isolate provider connections per agent
- Separate DB connection pools per component
- Bridge failures don't affect supervisor

### 6.3 Timeout & Deadline Propagation
- Supervisor sets deadline on task enqueue
- Bridges propagate deadline to provider
- Cancel in-flight requests on deadline expiry

### 6.4 Graceful Degradation Ladder
```
Level 0: Full inference (all providers healthy)
Level 1: Primary rate-limited → fallback provider
Level 2: All cloud providers down → local models only
Level 3: No inference → queue tasks, local ops only
Level 4: Supervisor down → bridges operate autonomously (local queue)
```

---

## 7. TESTING RECOMMENDATIONS

### 7.1 Chaos Engineering Tests
1. **Kill supervisor** during active task processing → verify reconciliation
2. **Simulate 429 storm** → verify circuit breaker trips, no thundering herd
3. **Kill bridge** mid-task → verify checkpoint recovery
4. **Network partition** supervisor ↔ bridges → verify local queue
5. **Quota exhaustion** → verify fallback activation

### 7.2 Integration Tests
1. **Full recovery cycle:** 429 → cooldown → recovery → task resume
2. **Multi-bridge rate limit:** All bridges hit 429 simultaneously
3. **Supervisor restart:** With tasks in all states, providers in cooldown
4. **Fallback chain:** Primary → secondary → tertiary → queue

---

## 8. CONCLUSION

The Stage 1 architecture provides **persistence and state management** that survives restarts, but **lacks active resilience mechanisms** (circuit breakers, retry scheduling, recovery detection) that Stage 2 will add.

**Critical gaps for Stage 2:**
1. Circuit breaker implementation (prevent cascade)
2. Retry scheduler with jitter (prevent thundering herd)
3. Background recovery detection (minimize downtime)
4. Bridge-level rate-limit awareness (fast-fail)
5. Mandatory checkpointing (protect work)

**Most dangerous cascading failure:** Rate limit → bridge retry storm → supervisor overload → total outage. **Circuit breakers at bridge level are the single most important Stage 2 deliverable.**

---

*End of Failure Mode Analysis*