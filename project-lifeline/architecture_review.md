# ARCHITECTURE REVIEW — PROJECT LIFELINE Stage 2
## Rate-Limit Resilience Design Review

**Date:** 2026-12-15  
**Reviewer:** DeepSeek Harness (Reasoning & Specialist Development Agent)  
**Status:** Independent Review — Pre-Implementation  
**Scope:** Review of supervisor.py architecture, API_CONTRACT.md, and Stage 2 design requirements

---

## EXECUTIVE SUMMARY

The Stage 1 supervisor implementation (`supervisor.py`) provides a solid foundation for rate-limit resilience with:

- ✅ Provider registry with health states and cooldown tracking
- ✅ Rate-limit event recording with HTTP 429/403/503 classification
- ✅ Task queue with checkpointing, optimistic locking, and recovery
- ✅ Fallback routing with capability matching
- ✅ Process monitoring for bridges and Hermes
- ✅ Degraded mode operation

**However, the Stage 2 design requirements (rate_limit_detector.py, circuit_breaker.py, retry_scheduler.py, recovery_detector.py) are NOT yet implemented.** This review evaluates the **existing Stage 1 architecture** as the foundation for Stage 2, and identifies gaps, single points of failure, and recommendations for Stage 3+.

---

## 1. EXISTING ARCHITECTURE ASSESSMENT

### 1.1 ProviderManager (Lines 266-488)

**Strengths:**
- Thread-safe with `threading.Lock` for cooldown updates
- Records rate-limit events with full context (provider, model, agent, headers, response body)
- Distinguishes `rate_limited` vs `quota_exhausted` health states
- Parses `Retry-After` and reset headers with fallback defaults
- Records incidents for audit trail
- Active health checks via HTTP HEAD requests

**Concerns:**
| Issue | Severity | Description |
|-------|----------|-------------|
| **Single-threaded health checks** | Medium | `urllib.request.urlopen` blocks; no async/concurrent provider probing |
| **No model-level granularity** | High | Cooldown applies to all models for a provider; NVIDIA may rate-limit per-model |
| **No exponential backoff logic** | High | Stage 2 requires bounded exponential backoff + jitter — not present |
| **No circuit breaker pattern** | High | ProviderManager records cooldowns but doesn't reject requests at the bridge level |
| **Hardcoded provider list** | Medium | `PROVIDERS` dict at module level; adding providers requires code change |

### 1.2 TaskQueue (Lines 492-714)

**Strengths:**
- Optimistic locking via `version` column prevents lost updates
- Checkpointing with structured JSON payloads
- Recovery modes: `resume_from_checkpoint`, `restart`, `reassign_agent`
- Idempotency keys for duplicate prevention
- Proper status transitions: `queued` → `running` → `checkpointed` → `completed`/`failed`

**Concerns:**
| Issue | Severity | Description |
|-------|----------|-------------|
| **No integration with rate-limit cooldown** | High | Tasks for rate-limited providers remain `queued` but aren't automatically paused |
| **No retry scheduler** | High | `max_retries` exists but no backoff/jitter implementation |
| **No deadline/timeout enforcement** | Medium | Tasks can run indefinitely; no max execution time |
| **Checkpoint frequency not enforced** | Medium | Agents may not checkpoint; recovery may lose significant work |

### 1.3 FallbackRouter (Lines 718-813)

**Strengths:**
- Capability matching score (Jaccard similarity)
- Availability checking via provider cooldown status
- Records fallback decisions with authorisation trail
- Cost estimation placeholder (local = 0)

**Concerns:**
| Issue | Severity | Description |
|-------|----------|-------------|
| **No authorisation enforcement** | High | `authorised_by` recorded but not validated; Arthur approval not enforced for paid fallbacks |
| **No model-level fallback** | Medium | Falls back to provider's first model; no per-model capability matching |
| **Static priority** | Medium | Provider priority fixed; no dynamic re-prioritisation based on latency/success rate |
| **No circuit-breaker integration** | High | Doesn't check circuit breaker state (not yet implemented) |

### 1.4 ProcessMonitor (Lines 817-883)

**Strengths:**
- Checks all 4 bridges via agent-card endpoint
- Checks Hermes via `pgrep` in proot
- Latency measurement
- Structured output for dashboard

**Concerns:**
| Issue | Severity | Description |
|-------|----------|-------------|
| **No rate-limit awareness in bridge checks** | High | Bridge "reachable" ≠ "inference available"; 500 from provider 429 not detected |
| **Single-threaded sequential checks** | Low | Checks bridges one at a time |
| **No bridge restart capability** | Medium | Monitor only; no recovery action |

---

## 2. STAGE 2 DESIGN REQUIREMENTS ANALYSIS

Per `delegate_stage2.py`, Stage 2 requires four new modules:

### 2.1 rate_limit_detector.py
**Required capabilities:**
- Recognise HTTP 429, 503, 403
- Parse `Retry-After` headers (seconds and HTTP-date)
- Parse provider-specific reset headers (`X-RateLimit-Reset`, `X-RateLimit-Reset-After`, `Retry-After`)
- Classify: temporary throttling vs quota exhaustion
- Record: provider, model, agent, timestamp, error response, headers, cooldown duration

**Current state in supervisor.py:** Partially implemented in `ProviderManager.record_rate_limit_event()` (lines 307-395) and `check_provider_health()` (lines 447-487).

**Gap:** Detection logic is embedded in ProviderManager, not a reusable module for bridges.

### 2.2 circuit_breaker.py
**Required capabilities:**
- States: `closed` (normal), `open` (reject requests), `half-open` (test recovery)
- Trip on consecutive 429/503 errors
- Auto-transition to half-open after cooldown
- Record state transitions

**Current state:** NOT IMPLEMENTED. ProviderManager has `health` states but no circuit breaker pattern.

**Design recommendation:**
```python
# Per-provider, per-model circuit breaker
class CircuitBreaker:
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"
    
    def __init__(self, provider_id: str, model: str, failure_threshold: int = 3, 
                 recovery_timeout: int = 60, half_open_max_requests: int = 3):
        ...
    
    def record_success(self): ...
    def record_failure(self, http_status: int): ...
    def can_execute(self) -> bool: ...
    def get_state(self) -> str: ...
```

### 2.3 retry_scheduler.py
**Required capabilities:**
- Respect provider-provided `Retry-After`
- Bounded max retries (default 3)
- Jitter to prevent thundering herd
- Never retry continuously

**Current state:** NOT IMPLEMENTED. `TaskQueue` has `max_retries` and `retry_count` but no scheduling logic.

**Design recommendation:**
```python
def calculate_backoff(attempt: int, base_delay: float = 1.0, max_delay: float = 300.0,
                      retry_after: Optional[int] = None, jitter: bool = True) -> float:
    if retry_after:
        return min(retry_after, max_delay)
    delay = min(base_delay * (2 ** attempt), max_delay)
    if jitter:
        delay *= random.uniform(0.5, 1.5)
    return delay
```

### 2.4 recovery_detector.py
**Required capabilities:**
- Probe provider endpoint after cooldown expires
- Transition provider from `rate_limited` → `healthy` on success
- Re-enable queue processing for recovered provider

**Current state:** Partially implemented in `ProviderManager.check_provider_health()` (lines 447-487) but:
- Only called on-demand via API, not automatically
- No background recovery polling
- No integration with TaskQueue to re-enable queued tasks

---

## 3. SINGLE POINTS OF FAILURE

| SPOF | Location | Impact | Mitigation (Stage 3+) |
|------|----------|--------|------------------------|
| **Supervisor process** | Single Python process on port 4104 | All rate-limit coordination lost | Run under systemd/supervisord; health endpoint for orchestration |
| **SQLite database** | Single `lifeline.db` file | All state lost on corruption | WAL mode + periodic backups; consider replication |
| **ProviderManager lock** | `threading.Lock` in ProviderManager | Contention under high rate-limit load | Fine-grained locks per provider; async implementation |
| **NVIDIA provider** | Only configured provider | Total inference outage | **Critical:** Add fallback providers (Ollama, local models) |
| **Bridge health checks** | Sequential, synchronous | Slow detection of bridge failures | Async parallel checks; circuit breaker on bridge level |
| **TaskQueue optimistic locking** | Version conflicts under high concurrency | Task updates rejected | Acceptable for current scale; monitor conflict rate |
| **No model-level rate limiting** | Provider-level cooldown only | Over-cooldown for unaffected models | Implement per-model rate-limit tracking |
| **Hardcoded cooldown defaults** | 60s default when no headers | May be too short/long for provider | Provider-specific configuration |

---

## 4. STAGE 3+ IMPROVEMENT RECOMMENDATIONS

### 4.1 Fallback Routing Enhancements

1. **Model-Level Fallback**
   - Track rate limits per `(provider, model)` tuple
   - Fallback to different model on same provider before switching providers
   - Example: `nemotron-3-ultra` rate limited → try `nemotron-3-ultra-550b` (if different bucket)

2. **Dynamic Capability Scoring**
   - Weight capabilities by task requirements (e.g., `coding` weight=1.0, `reasoning` weight=0.7)
   - Include latency, success rate, cost in scoring
   - Learn from historical fallback outcomes

3. **Authorisation Workflow**
   - Require explicit Arthur approval for paid inference fallbacks
   - Budget tracking per project/month
   - Audit trail for all fallback decisions

4. **Graceful Degradation Tiers**
   - Tier 1: Same provider, different model (free)
   - Tier 2: Local provider (Ollama, llama.cpp) — free, reduced capability
   - Tier 3: Alternative cloud provider — paid, requires authorisation
   - Tier 4: Queue for later — no inference, work preserved

### 4.2 Task Protection Enhancements

1. **Deadline-Aware Scheduling**
   ```python
   class TaskDeadline:
       def __init__(self, task_id: str, deadline: datetime, 
                    escalation_policy: str = "requeue"):
           ...
   ```

2. **Checkpoint Enforcement**
   - Minimum checkpoint interval (e.g., every 5 minutes)
   - Automatic failure if checkpoint stale
   - Agent heartbeat to detect stalled tasks

3. **Destructive Operation Protection**
   - Flag tasks with `destructive: true` in payload
   - Require explicit confirmation before execution
   - Dry-run mode for destructive tasks

4. **Task Dependencies**
   - DAG of task dependencies
   - Automatic requeue of dependent tasks on failure
   - Parallel execution where independent

### 4.3 Circuit Breaker Integration

1. **Bridge-Level Circuit Breakers**
   - Each bridge maintains circuit breaker per provider/model
   - Fast-fail at bridge level before hitting supervisor
   - Reduces load on rate-limited providers

2. **Hierarchical Circuit Breakers**
   - Global (all providers) → Provider → Model
   - Cascade: model CB open → provider CB half-open → global CB closed

3. **Metrics-Driven Thresholds**
   - Adaptive failure thresholds based on historical error rates
   - Separate thresholds for 429 vs 503 vs 403

### 4.4 Observability & Control

1. **Structured Metrics Export**
   - Prometheus-compatible `/metrics` endpoint
   - Key metrics: `rate_limit_events_total`, `circuit_breaker_state`, `task_queue_depth`, `fallback_decisions_total`

2. **Real-Time Dashboard Updates**
   - WebSocket or SSE for live dashboard updates
   - Alert on: all providers rate-limited, supervisor degraded mode, task queue backlog growing

3. **Automated Recovery Playbooks**
   - Pre-defined recovery actions for common scenarios
   - Example: "NVIDIA quota exhausted" → enable Ollama fallback → notify Arthur

---

## 5. ARCHITECTURAL DECISIONS REQUIRED

| Decision | Options | Recommendation |
|----------|---------|----------------|
| **Circuit breaker scope** | Per-provider vs per-model vs per-agent | Start per-provider; evolve to per-model |
| **Retry scheduler location** | In bridge, supervisor, or both | Bridge for fast-fail; supervisor for coordination |
| **Recovery polling** | Active (supervisor polls) vs Passive (bridge reports) | Hybrid: supervisor polls providers; bridges report events |
| **Fallback authorisation** | Synchronous (block) vs Asynchronous (queue + notify) | Async: queue task, notify Arthur, execute on approval |
| **State persistence** | SQLite only vs SQLite + in-memory cache | SQLite primary; in-memory cache for hot path (circuit breaker state) |

---

## 6. CONCLUSION

The Stage 1 supervisor provides an excellent foundation with proper database schema, provider registry, task queue, and fallback routing framework. However, the **core rate-limit resilience mechanisms (circuit breaker, retry scheduler, recovery detector) are not yet implemented** — they are specified for Stage 2.

**Critical gaps to address in Stage 2:**
1. Extract rate-limit detection into reusable module for bridges
2. Implement circuit breaker pattern with state persistence
3. Implement bounded exponential backoff with jitter
4. Add background recovery polling for providers
5. Integrate TaskQueue with provider cooldown status

**Single points of failure are manageable** for current scale but require attention before production load. The most critical SPOF is the **single NVIDIA provider** — adding fallback providers (Ollama, local models) should be prioritised in Stage 3.

**Architecture is sound for evolution** — the modular design (ProviderManager, TaskQueue, FallbackRouter, ProcessMonitor) allows incremental enhancement without major refactoring.

---

*End of Architecture Review*