# LIFELINE Supervisor & Rate-Limit Resilience Components
## Independent Architecture Review

**Reviewer:** DeepSeek Harness (ARTHURCORP Reasoning & Specialist Development Agent)
**Date:** 2026-12-14
**Scope:** 10 core components of PROJECT LIFELINE Stages 1-4

---

## Executive Summary

The LIFELINE system is a well-structured, multi-stage resilience architecture for ARTHURCORP's inference provider ecosystem. The codebase demonstrates solid engineering practices: deterministic Python (no LLM dependencies), thread-safe SQLite with WAL mode, clear separation of concerns, and progressive enhancement across stages.

**Overall Assessment: STRONG** — Production-ready for Stages 1-3; Stage 4 (fallback routing) has architectural gaps requiring attention before production deployment.

---

## Components Reviewed

| # | Component | File | Lines | Stage |
|---|-----------|------|-------|-------|
| 1 | Supervisor Daemon | `supervisor.py` | 1,965 | 1 |
| 2 | Rate Limit Detector | `rate_limit_detector.py` | 288 | 2 |
| 3 | Circuit Breaker | `circuit_breaker.py` | 170 | 2 |
| 4 | Retry Scheduler | `retry_scheduler.py` | 161 | 2 |
| 5 | Recovery Detector | `recovery_detector.py` | 178 | 2 |
| 6 | Safe Recovery Manager | `safe_recovery.py` | 368 | 3 |
| 7 | Provider Registry | `provider_registry.py` | 280 | 4 |
| 8 | Capability Matcher | `capability_matcher.py` | 206 | 4 |
| 9 | Cost Controller | `cost_control.py` | 214 | 4 |
| 10 | Fallback Router | `fallback_router.py` | 321 | 4 |
| 11 | Fallback Reporter | `fallback_reporting.py` | 235 | 4 |

---

## 1. Single Points of Failure (SPOF)

### 1.1 CRITICAL: Supervisor Process is a Hard SPOF
**Location:** `supervisor.py` — `LifelineSupervisor` class, single-threaded HTTP server

The entire LIFELINE system runs as a single Python process on port 4104:
- No HA/redundancy mechanism
- No leader election or failover
- If the process crashes, **all** rate-limit tracking, circuit breakers, fallback routing, and task queue protection are lost
- Monitor thread (`_monitor_loop`) runs in same process — if it deadlocks, health checks stop

**Impact:** Complete loss of resilience infrastructure during supervisor downtime.

**Mitigation Required:**
- Run supervisor under systemd/supervisord with auto-restart
- Consider a lightweight watchdog process (separate PID) that can restart supervisor
- Export critical state (provider health, circuit breaker states) to DB on every change for fast recovery

---

### 1.2 HIGH: Single SQLite Database File
**Location:** `supervisor.py` — `DB_PATH = LIFELINE_DIR / "lifeline.db"`

- All 10 components depend on one SQLite file
- SQLite WAL mode helps concurrency but **single-writer** limitation remains
- Database corruption = total system failure
- No replication, no backup automation in code

**Impact:** Database issues cascade to all components simultaneously.

**Mitigation Required:**
- Automated hourly backups (cron + `.backup` command)
- Consider read-replica for dashboard queries (separate connection)
- Document disaster recovery procedure

---

### 1.3 HIGH: ProviderRegistry Depends on Single Config File
**Location:** `provider_registry.py` lines 66-102

```python
models_json_paths = [
    "/data/data/ai.antigem/files/home/.pi/agent/models.json",
    os.path.expanduser("~/.pi/agent/models.json"),
    os.path.expanduser("~/ai-workspace/models.json"),
]
```

- Only loads from Pi's `models.json` — if Pi is reconfigured or file moves, **all providers disappear**
- No fallback to environment variables, Kubernetes ConfigMaps, or etcd
- No hot-reload — requires supervisor restart

**Impact:** Provider registry becomes empty silently; fallback routing fails completely.

---

### 1.4 MEDIUM: In-Memory Circuit Breakers & Detectors
**Location:** `supervisor.py` lines 286-289, `ProviderManager.__init__`

```python
self._detectors: dict[str, RateLimitDetector] = {}
self._circuit_breakers: dict[str, CircuitBreaker] = {}
self._retry_scheduler = RetryScheduler()
self._recovery_detector = RecoveryDetector()
```

- All circuit breaker state, detector history, retry schedules, recovery probe history are **in-memory only**
- Supervisor restart = total loss of circuit breaker state (all circuits reset to CLOSED)
- No persistence of `consecutive_failures`, `tripped_at`, `half_open_requests`

**Impact:** After restart, hammering a still-rate-limited provider until thresholds re-tripped.

---

### 1.5 MEDIUM: Idempotency Keys In-Memory Only
**Location:** `safe_recovery.py` lines 113-114, 277-284

```python
self._idempotency_keys: dict[str, str] = {}  # key -> task_id
```

- Duplicate execution prevention **lost on restart**
- Same idempotency key could create duplicate tasks after supervisor restart

---

## 2. Cascading Failure Scenarios

### 2.1 CRITICAL: Provider-Wide Outage → Total Inference Blackout
**Flow:** Primary provider (NVIDIA) quota exhausted → no alternatives configured → all tasks queued → agents stall → Hermes times out → Arthur sees system-wide failure

**Code Evidence:** `fallback_router.py` lines 167-191
```python
available = self.provider_registry.get_available_providers(...)
alternatives = [p for p in available if p["provider_id"] != primary_provider]
if not alternatives:
    return FallbackDecision(..., decision="queue_for_later", inference_available=False)
```

- **No local/offline model fallback** (e.g., ollama, llama.cpp)
- **No graceful degradation** to cached responses or reduced-capability mode
- Tasks simply pile up in `queued` status indefinitely

---

### 2.2 HIGH: Circuit Breaker + Recovery Detector Race Condition
**Location:** `supervisor.py` lines 563-578 (`check_provider_health`) + `recovery_detector.py` lines 51-82

```python
# In check_provider_health:
cb = self._circuit_breakers.get(provider_id)
if cb and cb.state == CircuitState.OPEN:
    return {"health": "circuit_open", ...}  # Returns early, NO probe

# In _check_providers (monitor loop):
if cb and cb.state == CircuitState.OPEN:
    cb_status = cb.get_status()
    if cb_status["retry_after_seconds"] <= 0:
        self.provider_manager.check_provider_health(pid)  # This WILL probe
```

**Race:** Monitor loop calls `check_provider_health` which returns early due to OPEN circuit breaker, but then monitor loop checks `retry_after_seconds <= 0` and calls it again. The probe logic is split across two paths with different behaviours.

**Cascade:** Provider recovers → circuit breaker HALF_OPEN → probe fails (transient network) → circuit breaker OPEN again → 60s recovery_timeout → repeat. Thrashing.

---

### 2.3 HIGH: Stale Task Detection → Incident Storm
**Location:** `supervisor.py` lines 1900-1933 (`_check_stale_tasks`)

```python
def _check_stale_tasks(self):
    stale_tasks = self.task_queue.detect_stale_tasks()
    for task in stale_tasks:
        # INSERT INTO incidents FOR EACH STALE TASK
```

- Runs every 30 seconds (`time.sleep(30)` in `_monitor_loop`)
- If 50 tasks are stale (e.g., agent bridge crashed), **50 incidents inserted per 30s**
- Incident table grows unbounded; dashboard queries slow down

---

### 2.4 MEDIUM: Retry Scheduler + Circuit Breaker Deadlock
**Location:** `retry_scheduler.py` lines 56-131 + `circuit_breaker.py` lines 95-121

- `RetryScheduler.schedule_retry()` respects `retry_after` from provider
- `CircuitBreaker.allow_request()` blocks requests when OPEN
- **No coordination:** Retry scheduler may schedule retry at T+10s, but circuit breaker stays OPEN until T+60s
- Result: Retry fires → circuit breaker rejects → records failure → extends circuit breaker OPEN state

---

### 2.5 MEDIUM: Degraded Mode Detection Too Coarse
**Location:** `supervisor.py` lines 1874-1898 (`_detect_degraded_mode`)

```python
healthy = [p for p in providers if p["health"] == "healthy"]
if not healthy and not current_state["degraded_mode"]:
    # Enter degraded mode
elif healthy and current_state["degraded_mode"]:
    # Exit degraded mode
```

- Binary: ALL healthy vs NONE healthy
- No partial degraded mode (e.g., "coding tasks degraded, chat tasks healthy")
- No per-capability degraded mode

---

## 3. Security Vulnerabilities

### 3.1 HIGH: No Authentication on Supervisor API
**Location:** `supervisor.py` — `LifelineHandler` class, all HTTP endpoints

- Port 4104 exposes **full control** over:
  - Task queue (create, complete, fail, recover tasks)
  - Provider registry (health, rate-limit events)
  - Fallback routing decisions
  - Cost control policy (authorise paid providers, block models)
  - Degraded mode toggle
  - Supervisor shutdown (via PID file manipulation)

**Anyone with network access to 127.0.0.1:4104 can:**
- Inject malicious tasks with arbitrary payloads
- Disable cost controls → unauthorised paid inference
- Force fallback to inferior models
- Clear circuit breakers → hammer rate-limited providers
- Delete/modify database via SQL injection (see 3.2)

---

### 3.2 MEDIUM: SQL Injection Risk in Dynamic Queries
**Location:** Multiple files using f-string query building

```python
# supervisor.py line 1169-1171
task_counts = self.supervisor.task_queue.db.fetchall(
    "SELECT status, COUNT(*) as cnt FROM tasks GROUP BY status"
)
# Safe here, but pattern exists elsewhere

# fallback_reporting.py line 85-88
def _get_table_columns(self, table_name: str) -> List[str]:
    rows = self.db.fetchall(f"PRAGMA table_info({table_name})")  # table_name NOT parameterized
```

- `table_name` in `_get_table_columns` is user-controlled via no current path, but pattern is dangerous
- All `fetchall`/`execute` use parameterized queries correctly **except** PRAGMA statements

---

### 3.3 MEDIUM: Cost Control Authorisation Bypass
**Location:** `cost_control.py` lines 91-101, `supervisor.py` lines 1502-1510

```python
# cost_control.py
def authorise_paid_provider(self, provider_id: str, authorised_by: str = "Arthur"):
    with self._lock:
        if provider_id not in self.policy.authorised_paid_providers:
            self.policy.authorised_paid_providers.append(provider_id)

# supervisor.py POST /v1/fallback/cost/authorise
provider_id = data.get("provider_id")
model = data.get("model")
authorised_by = data.get("authorised_by", "Arthur")  # Defaults to "Arthur"!
if provider_id:
    self.supervisor.cost_controller.authorise_paid_provider(provider_id, authorised_by)
```

- **No verification** that `authorised_by` is actually Arthur
- Any API caller can authorise paid providers by sending `"authorised_by": "Arthur"`
- Default parameter makes it trivial

---

### 3.4 MEDIUM: Path Traversal in Log/File Operations
**Location:** `supervisor.py` lines 43-47, 75-84

```python
WORKSPACE = Path(os.path.expanduser("~/ai-workspace"))
LIFELINE_DIR = WORKSPACE / "project-lifeline"
DB_PATH = LIFELINE_DIR / "lifeline.db"
LOG_DIR = LIFELINE_DIR / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
```

- `expanduser("~")` resolves to `/root` or `/home/user`
- If `HOME` env var manipulated, could write outside intended directory
- Not directly exploitable but poor practice

---

### 3.5 LOW: Subprocess Command Injection in Hermes Check
**Location:** `supervisor.py` lines 1009-1011

```python
result = subprocess.run(
    ["proot-distro", "login", "ubuntu", "--", "bash", "-lc", "pgrep -af '[h]ermes gateway run'"],
    capture_output=True, text=True, timeout=5
)
```

- Fixed command array (good) — no injection
- But depends on `proot-distro` being available and configured
- If `proot-distro` compromised, command runs as supervisor user

---

### 3.6 LOW: HTTP Health Checks Follow Redirects
**Location:** `provider_manager.py` lines 581-586, `recovery_detector.py` lines 104-108

```python
req = urllib.request.Request(provider["endpoint"], method="HEAD")
with urllib.request.urlopen(req, timeout=5) as response:
```

- `urlopen` **follows redirects by default** (HTTP 3xx)
- Malicious provider could redirect to internal metadata service (SSRF)
- Should disable redirects or validate final URL

---

## 4. Missing Requirements

### 4.1 CRITICAL: No Local/Offline Model Fallback
**Requirement:** When ALL external providers fail, system must still process critical tasks.

**Gap:** `ProviderRegistry._load_from_configs()` only loads from Pi's `models.json` (external NVIDIA API). No support for:
- ollama (local)
- llama.cpp (local)
- vLLM/TGI self-hosted
- Any provider not in Pi's config

**Impact:** Total inference blackout during provider outages.

---

### 4.2 CRITICAL: No Task Priority Preemption in Degraded Mode
**Requirement:** Critical tasks should get priority when resources constrained.

**Gap:** `TaskQueue.enqueue_task()` accepts `priority` but:
- `_monitor_loop` processes all tasks FIFO
- `fallback_router.route()` has `is_critical` flag but only affects model selection, not queue position
- No priority-based scheduling or preemption

---

### 4.3 HIGH: No Observability/Metrics Export
**Requirement:** Prometheus metrics, structured logging, distributed tracing.

**Gap:**
- Only file + stdout logging (`supervisor.py` lines 77-85)
- No `/metrics` endpoint
- No OpenTelemetry integration
- No correlation IDs across components

---

### 4.4 HIGH: No Configuration Management
**Requirement:** Externalised, versioned, validated configuration.

**Gap:**
- Hardcoded constants throughout (ports, timeouts, thresholds, paths)
- `DEFAULT_TEMP_COOLDOWN = 60`, `DEFAULT_QUOTA_COOLDOWN = 3600`, `MAX_COOLDOWN = 86400` in `rate_limit_detector.py`
- `STALE_THRESHOLD_SECONDS = 600` in `safe_recovery.py`
- `probe_timeout = 10` in `recovery_detector.py`
- No config file, no env var overrides, no schema validation

---

### 4.5 HIGH: No Database Migration Framework
**Requirement:** Safe schema evolution.

**Gap:** `fallback_reporting.py` lines 56-76 has **ad-hoc migration**:
```python
existing_columns = self._get_table_columns("fallback_decisions")
if "decision" not in existing_columns:
    self.db.execute("ALTER TABLE fallback_decisions ADD COLUMN decision TEXT...")
```
- No version tracking, no rollback, no dependency ordering
- Will fail catastrophically on concurrent migrations

---

### 4.6 MEDIUM: No Graceful Degradation for Non-Critical Capabilities
**Requirement:** When coding model unavailable, offer chat-only model with warning.

**Gap:** `capability_matcher.py` `is_inferior` logic (lines 96-98):
```python
critical_caps = {"coding", "reasoning", "analysis"}
misses_critical = bool(missing & critical_caps)
is_inferior = (compatibility_score < 0.7) or misses_critical
```
- Binary: inferior or not
- No "partial capability" mode (e.g., "can do chat, cannot do coding")
- `fallback_router` only checks `is_critical` task flag

---

### 4.7 MEDIUM: No Circuit Breaker State Persistence
**Requirement:** Survive supervisor restart without re-hammering recovering provider.

**Gap:** See SPOF 1.4 — all circuit breaker state in memory.

---

### 4.8 MEDIUM: No Rate-Limit Headers Standardization
**Requirement:** Consistent handling across providers.

**Gap:** `rate_limit_detector.py` has NVIDIA-specific headers (lines 85-86) but no extensibility:
```python
NVIDIA_RESET_HEADERS = ("X-NVIDIA-RateLimit-Reset", "x-nvidia-ratelimit-reset")
```
- Adding new provider requires code change
- No plugin/registration mechanism

---

### 4.9 LOW: No Task TTL / Auto-Expiration
**Requirement:** Abandoned tasks cleaned up automatically.

**Gap:** Tasks in `queued`/`running`/`checkpointed`/`awaiting_recovery` persist forever. No TTL, no max-age cleanup job.

---

### 4.10 LOW: No Multi-Tenancy / Project Isolation
**Requirement:** Separate task queues, rate limits, cost budgets per project.

**Gap:** `project_id` field exists in tasks table but:
- No per-project rate limits
- No per-project cost budgets
- No project-scoped provider registry

---

## 5. Improvement Recommendations

### 5.1 Immediate (Before Production)

| # | Recommendation | Component | Effort |
|---|----------------|-----------|--------|
| 1 | Add API authentication (HMAC or mTLS) to supervisor | `supervisor.py` | Medium |
| 2 | Persist circuit breaker state to DB on every transition | `circuit_breaker.py`, `supervisor.py` | Low |
| 3 | Persist idempotency keys to DB | `safe_recovery.py`, `Database` | Low |
| 4 | Add config file (YAML/TOML) with env var overrides | All components | Medium |
| 5 | Implement local provider fallback (ollama) in ProviderRegistry | `provider_registry.py` | Medium |
| 6 | Fix cost control authorisation — require cryptographic proof | `cost_control.py`, `supervisor.py` | High |
| 7 | Add rate limiting on supervisor API itself | `supervisor.py` | Low |
| 8 | Disable HTTP redirects in health checks | `provider_manager.py`, `recovery_detector.py` | Low |

---

### 5.2 Short-Term (Stage 4 Completion)

| # | Recommendation | Component | Effort |
|---|----------------|-----------|--------|
| 9 | Implement priority-based task scheduling with preemption | `TaskQueue`, `supervisor.py` | High |
| 10 | Add Prometheus `/metrics` endpoint | `supervisor.py` | Medium |
| 11 | Implement database migration framework (alembic-style) | `Database`, `fallback_reporting.py` | Medium |
| 12 | Coordinate retry scheduler with circuit breaker | `retry_scheduler.py`, `circuit_breaker.py` | Medium |
| 13 | Add per-capability degraded mode | `supervisor.py` (`_detect_degraded_mode`) | Medium |
| 14 | Implement provider plugin system for rate-limit headers | `rate_limit_detector.py` | Medium |
| 15 | Add task TTL and cleanup job | `TaskQueue`, `_monitor_loop` | Low |
| 16 | Add structured logging with correlation IDs | All components | Medium |

---

### 5.3 Architectural (Post-Stage 4)

| # | Recommendation | Rationale |
|---|----------------|-----------|
| 17 | **Split supervisor into microservices**: API gateway, Task Queue Service, Provider Health Service, Fallback Router Service | Eliminates SPOF, enables independent scaling, allows HA per component |
| 18 | **Replace SQLite with PostgreSQL** (or keep SQLite + add read replicas) | Removes single-writer bottleneck, enables concurrent readers |
| 19 | **Add event sourcing** for task/provider state changes | Full audit trail, replay capability, easier debugging |
| 20 | **Implement distributed tracing** (OpenTelemetry) | End-to-end visibility across agents → supervisor → providers |
| 21 | **Add chaos engineering hooks** for testing failure scenarios | Validate resilience assumptions automatically |
| 22 | **Formal verification** of state machines (TaskState, CircuitState) | Eliminate invalid transition bugs |

---

## 6. Component-Specific Findings

### 6.1 `supervisor.py` — Main Daemon
**Strengths:** Clean architecture, comprehensive API, good error responses (RFC 7807), WAL mode SQLite, signal handling.

**Issues:**
- Lines 1747-1753: `ThreadingHTTPServer` creates unbounded threads — no thread pool limit
- Line 1749: Monitor thread daemon=True — may lose in-flight work on shutdown
- Lines 1423-1433: Task creation accepts arbitrary `payload` dict — no schema validation
- Lines 1880-1898: Degraded mode detection fires incident on EVERY check when all providers down (every 30s)

---

### 6.2 `rate_limit_detector.py`
**Strengths:** Comprehensive header parsing, quota vs temporary classification, NVIDIA-specific handling, bounded cooldowns.

**Issues:**
- Lines 183-189: 403 detection relies on English keywords ("quota", "exceeded", "billing") — fails for non-English error messages
- Line 214: `retry_after` takes priority but may be 0 (valid per RFC 7231) — should treat 0 as "retry immediately"
- Lines 251-265: `_parse_reset_to_seconds` assumes UTC — some providers return local time

---

### 6.3 `circuit_breaker.py`
**Strengths:** Standard three-state implementation, configurable thresholds, history tracking, thread-safe.

**Issues:**
- Line 106-111: Transition from OPEN→HALF_OPEN happens **inside** `allow_request()` — not atomic with request processing
- Line 86-89: HALF_OPEN failure immediately trips to OPEN — no grace for transient errors
- No "success count in CLOSED state" metric — can't tune `failure_threshold` empirically

---

### 6.4 `retry_scheduler.py`
**Strengths:** Bounded exponential backoff, jitter, respects provider headers, quota-aware.

**Issues:**
- Line 54: `_schedules` dict grows unbounded — `clear_task()` only called externally
- Line 143: `get_due_retries()` scans ALL tasks every call — O(n) with no indexing
- No integration with circuit breaker (see cascading failure 2.4)

---

### 6.5 `recovery_detector.py`
**Strengths:** Callback-based recovery notification, probe history, timeout handling.

**Issues:**
- Line 105: HEAD request — some providers reject HEAD, need GET fallback
- Line 159-161: `probe_if_ready` calls `should_probe` then `probe` — not atomic, race with monitor loop
- No exponential backoff on repeated probe failures

---

### 6.6 `safe_recovery.py`
**Strengths:** Formal state machine, keyword-based classification, idempotency keys, stale detection.

**Issues:**
- Lines 94-105: Keyword lists are English-only, brittle (e.g., "format" matches "format code" AND "format disk")
- Line 147-156: `files_modified` and `pending_actions` from payload — but payload is user-controlled, can be spoofed
- Line 270-275: `check_idempotency` uses in-memory dict — **lost on restart** (SPOF 1.5)

---

### 6.7 `provider_registry.py`
**Strengths:** Thread-safe, loads from existing config, filters by capabilities/auth, no API key exposure.

**Issues:**
- Lines 66-102: Single config source (Pi's models.json), no hot-reload, no fallback sources
- Lines 229-230: `exclude_rate_limited` filters out `circuit_open` but `ProviderStatus` has no `circuit_open` health value
- Line 91: `auth_configured=bool(provider_data.get("apiKey"))` — treats empty string as True

---

### 6.8 `capability_matcher.py`
**Strengths:** Clear scoring, critical capability detection, ranking with priority tiebreaker.

**Issues:**
- Lines 14-19: `MODEL_CAPABILITIES` hardcoded — only knows Nemotron 3 Ultra
- Line 98: `is_inferior` threshold (0.7) and critical caps hardcoded — not configurable
- No model capability discovery from provider APIs

---

### 6.9 `cost_control.py`
**Strengths:** Paid inference blocking, daily limits, authorisation tracking, usage logging.

**Issues:**
- Lines 63-70: `is_paid_authorised` checks provider OR model — should be AND for defense-in-depth
- Lines 115-146: `can_use_provider` doesn't check if provider is actually healthy
- Line 174: `_daily_usage` dict never cleaned up — memory leak over months

---

### 6.10 `fallback_router.py`
**Strengths:** Clear decision flow, capability-aware, cost control integration, critical task protection.

**Issues:**
- Lines 135-138: `is_provider_wide` logic assumes health states — but `circuit_open` not in provider health enum
- Lines 193-203: `rank_providers` called with `alternatives` but each provider may have multiple models — creates cartesian product
- Lines 224-225: `is_fallback_paid = is_paid` — assumes same paid status, but fallback provider may have different pricing
- Lines 253-268: Inferior fallback check **after** cost control — should check inferiority first for critical tasks

---

### 6.11 `fallback_reporting.py`
**Strengths:** Comprehensive reporting, DB persistence, migration logic, dashboard-ready.

**Issues:**
- Lines 56-76: Migration logic runs on EVERY `__init__` — should run once
- Line 87: `_get_table_columns` uses f-string (SQL injection risk, see 3.2)
- Lines 226-234: `_count_available_fallbacks` counts distinct providers from fallback_decisions table — but this table only has records when fallback USED, not when available

---

## 7. Code Quality Metrics

| Metric | Assessment |
|--------|------------|
| **Cyclomatic Complexity** | Most functions < 10; `_monitor_loop`, `route`, `record_rate_limit_event` > 20 — consider decomposition |
| **Function Length** | Most < 50 lines; `record_rate_limit_event` (63), `route` (85), `_get_dashboard_data` (155) — split |
| **Nesting Depth** | Max 5-6 in monitor loop — acceptable |
| **Type Hints** | Excellent — comprehensive dataclasses, Optional, List, Dict throughout |
| **Docstrings** | Excellent — every class and public method documented |
| **Error Handling** | Good — try/except with logging, but some bare `except Exception` |
| **Thread Safety** | Good — locks used consistently, but some TOCTOU races |

---

## 8. Test Coverage Gaps

No test files found in `/root/ai-workspace/project-lifeline/`. Critical untested paths:

1. Circuit breaker state transitions under concurrency
2. Retry scheduler + circuit breaker interaction
3. Fallback routing with multiple providers/models
4. Cost control authorisation bypass attempts
5. Stale task detection with various timestamp formats
6. Provider registry config loading from multiple sources
7. Recovery detector probe success/failure transitions
8. Safe recovery classification edge cases (mixed keywords)
9. Database migration idempotency
10. Supervisor API authentication/authorisation

---

## 9. Summary Risk Matrix

| Risk | Likelihood | Impact | Priority |
|------|------------|--------|----------|
| Supervisor SPOF | High | Critical | P0 |
| No auth on API | High | Critical | P0 |
| Cost control bypass | Medium | High | P0 |
| No local fallback | High | High | P1 |
| Circuit breaker state loss | High | Medium | P1 |
| Config single source | Medium | High | P1 |
| Cascading incident storm | Medium | Medium | P2 |
| SQL injection (PRAGMA) | Low | Medium | P2 |
| Race conditions (CB/Recovery) | Medium | Medium | P2 |
| No observability | High | Medium | P2 |
| No config management | High | Medium | P2 |
| No DB migrations | Medium | Medium | P3 |

---

## 10. Final Recommendation

**LIFELINE Stages 1-3 (Supervisor, Rate-Limit Resilience, Safe Recovery): APPROVED FOR STAGING** with P0/P1 fixes applied.

**LIFELINE Stage 4 (Fallback Routing): NOT READY FOR PRODUCTION** — requires:
1. Local provider fallback implementation (P1)
2. Priority-based task scheduling (P1)
3. Circuit breaker state persistence (P1)
4. Cost control authorisation hardening (P0)
5. API authentication (P0)
6. Configuration externalisation (P1)

**Estimated effort to production-ready:** 2-3 weeks with 2 engineers.

---

*End of Review*