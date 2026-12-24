# LIFELINE SUPERVISOR — REST API CONTRACT
## Port 4104 — Independent Local Recovery System

**Version:** 1.0  
**Date:** 2026-12-14  
**Status:** DRAFT — For review by Hermes, OpenCode, Pi  
**Authority:** This contract must be agreed upon before Stage 1 implementation begins (per Arthur's clarification 11.4)

---

## 1. DESIGN PRINCIPLES

- **Independent of Hermes** — Supervisor runs without Hermes, AI inference, or external dependencies
- **Local-only** — No outbound network calls except provider health checks
- **SQLite WAL** — Single-file, ACID, zero-config persistence
- **Idempotent endpoints** — Safe to retry
- **Explicit versioning** — API version in URL path: `/v1/`
- **Structured errors** — RFC 7807 problem details
- **Health/readiness endpoints** — For orchestration

---

## 2. BASE URL

```
http://127.0.0.1:4104/v1
```

---

## 3. COMMON RESPONSE FORMATS

### 3.1 Success Response
```json
{
  "success": true,
  "data": { ... },
  "meta": {
    "request_id": "uuid",
    "timestamp": "2026-12-14T12:00:00Z",
    "version": 1
  }
}
```

### 3.2 Error Response (RFC 7807)
```json
{
  "success": false,
  "error": {
    "type": "https://arthurcorp.dev/errors/RATE_LIMITED",
    "title": "Provider Rate Limited",
    "status": 429,
    "detail": "NVIDIA provider returned 429. Cooldown until 2026-12-14T12:05:00Z",
    "instance": "/v1/provider/nvidia/health",
    "retry_after_seconds": 300
  },
  "meta": {
    "request_id": "uuid",
    "timestamp": "2026-12-14T12:00:00Z"
  }
}
```

### 3.3 Error Types
| Type URI | HTTP Status | Meaning |
|----------|-------------|---------|
| `.../RATE_LIMITED` | 429 | Provider rate limit hit |
| `.../QUOTA_EXHAUSTED` | 403 | Provider quota exhausted |
| `.../PROVIDER_UNAVAILABLE` | 503 | Provider unreachable |
| `.../TASK_NOT_FOUND` | 404 | Task ID not found |
| `.../VERSION_CONFLICT` | 409 | Optimistic lock failure |
| `.../VALIDATION_ERROR` | 400 | Request validation failed |
| `.../INTERNAL_ERROR` | 500 | Supervisor internal error |

---

## 4. PROVIDER REGISTRY ENDPOINTS

### 4.1 List All Providers
```
GET /v1/providers
```
**Response:**
```json
{
  "providers": [
    {
      "provider_id": "nvidia",
      "name": "NVIDIA NIM",
      "endpoint": "https://integrate.api.nvidia.com/v1",
      "models": ["nvidia/nemotron-3-ultra-550b-a55b"],
      "auth_configured": true,
      "capabilities": ["chat", "completion"],
      "health": "healthy|degraded|unavailable|rate_limited|quota_exhausted",
      "rate_limit_status": {
        "remaining": 45,
        "reset_at": "2026-12-14T12:05:00Z",
        "limit": 100,
        "window_seconds": 60
      },
      "last_success": "2026-12-14T11:58:00Z",
      "last_failure": null,
      "cooldown_until": null,
      "usage_today": 1250
    }
  ]
}
```

### 4.2 Get Provider Details
```
GET /v1/providers/{provider_id}
```

### 4.3 Provider Health Check (triggers active check)
```
POST /v1/providers/{provider_id}/health-check
```
**Response:** Updated provider object with fresh health status

### 4.4 Register Provider (for future fallback providers)
```
POST /v1/providers
```
**Request:**
```json
{
  "provider_id": "ollama",
  "name": "Ollama Local",
  "endpoint": "http://127.0.0.1:11434/v1",
  "models": ["llama3.1:70b", "codellama:34b"],
  "auth_configured": true,
  "capabilities": ["chat", "completion"],
  "priority": 10
}
```

---

## 5. RATE-LIMIT & COOLDOWN ENDPOINTS

### 5.1 Get Provider Cooldown Status
```
GET /v1/providers/{provider_id}/cooldown
```
**Response:**
```json
{
  "provider_id": "nvidia",
  "status": "cooldown",
  "reason": "rate_limit_429",
  "cooldown_until": "2026-12-14T12:05:00Z",
  "retry_after_seconds": 180,
  "model_specific": false,
  "affected_models": ["nvidia/nemotron-3-ultra-550b-a55b"],
  "last_429_at": "2026-12-14T11:59:30Z",
  "retry_after_header": 180,
  "reset_header": "2026-12-14T12:05:00Z"
}
```

### 5.2 Record Rate-Limit Event (called by bridges)
```
POST /v1/providers/{provider_id}/rate-limit-event
```
**Request:**
```json
{
  "model": "nvidia/nemotron-3-ultra-550b-a55b",
  "agent_id": "opencode",
  "timestamp": "2026-12-14T11:59:30Z",
  "http_status": 429,
  "retry_after_header": 180,
  "reset_header": "2026-12-14T12:05:00Z",
  "response_body": "...",
  "is_quota_exhausted": false
}
```
**Response:** Updated cooldown status

---

## 6. TASK QUEUE ENDPOINTS

### 6.1 Enqueue Task
```
POST /v1/tasks
```
**Request:**
```json
{
  "task_id": "auto-generated-uuid",
  "agent_id": "opencode",
  "project_id": "project-lifeline",
  "description": "Implement supervisor daemon",
  "priority": "normal",
  "payload": {
    "context_id": "ctx-abc123",
    "prompt": "Full task prompt...",
    "required_capabilities": ["coding", "software_development"]
  },
  "checkpoint": null,
  "files_modified": [],
  "pending_actions": [],
  "max_retries": 3,
  "idempotency_key": "optional-client-key"
}
```
**Response:** Created task with `task_id`, `status: "queued"`, `created_at`

### 6.2 Get Task Status
```
GET /v1/tasks/{task_id}
```
**Response:**
```json
{
  "task_id": "uuid",
  "agent_id": "opencode",
  "project_id": "project-lifeline",
  "description": "Implement supervisor daemon",
  "status": "queued|running|checkpointed|completed|failed|awaiting_recovery",
  "priority": "normal",
  "payload": { ... },
  "checkpoint": { "step": 3, "output": "...", "files": ["supervisor.py"] },
  "files_modified": ["supervisor.py"],
  "pending_actions": ["write supervisor.py", "write tests"],
  "failure_reason": null,
  "recovery_status": "not_needed|pending|in_progress|completed|failed",
  "created_at": "2026-12-14T12:00:00Z",
  "started_at": "2026-12-14T12:00:05Z",
  "completed_at": null,
  "last_checkpoint_at": "2026-12-14T12:05:00Z",
  "retry_count": 0,
  "max_retries": 3
}
```

### 6.3 List Tasks (with filters)
```
GET /v1/tasks?agent_id=opencode&status=running&project_id=project-lifeline&limit=50&offset=0
```

### 6.4 Update Task Checkpoint (called by agent/bridge)
```
PATCH /v1/tasks/{task_id}/checkpoint
```
**Request:**
```json
{
  "checkpoint": {
    "step": 3,
    "output": "Partial implementation...",
    "files": ["supervisor.py", "models.py"]
  },
  "files_modified": ["supervisor.py", "models.py"],
  "pending_actions": ["write tests", "run verification"]
}
```

### 6.5 Mark Task Complete
```
PATCH /v1/tasks/{task_id}/complete
```
**Request:**
```json
{
  "output": "Supervisor implemented and tested",
  "files_modified": ["supervisor.py", "models.py", "tests.py"],
  "result": "success"
}
```

### 6.6 Mark Task Failed
```
PATCH /v1/tasks/{task_id}/fail
```
**Request:**
```json
{
  "failure_reason": "OpenCode server unavailable",
  "recovery_action": "retry_with_fallback|queue_for_later|manual_intervention",
  "preserve_checkpoint": true
}
```

### 6.7 Request Task Recovery
```
POST /v1/tasks/{task_id}/recover
```
**Request:**
```json
{
  "recovery_mode": "resume_from_checkpoint|restart|reassign_agent",
  "new_agent_id": "optional-aider"
}
```

---

## 7. FALLBACK ROUTING ENDPOINTS

### 7.1 Get Fallback Options for Task
```
GET /v1/fallback/options?agent_id=opencode&required_capabilities=coding,software_development&primary_provider=nvidia
```
**Response:**
```json
{
  "primary": {
    "provider_id": "nvidia",
    "model": "nvidia/nemotron-3-ultra-550b-a55b",
    "available": false,
    "reason": "rate_limited",
    "cooldown_until": "2026-12-14T12:05:00Z"
  },
  "alternatives": [
    {
      "provider_id": "ollama",
      "model": "codellama:34b",
      "capabilities_match": 0.85,
      "available": true,
      "cost_estimate": 0,
      "requires_authorisation": false,
      "downgrade_warning": "Reduced context window (16k vs 131k)"
    }
  ],
  "recommendation": "use_alternative",
  "selected": {
    "provider_id": "ollama",
    "model": "codellama:34b"
  }
}
```

### 7.2 Record Fallback Decision
```
POST /v1/fallback/decision
```
**Request:**
```json
{
  "task_id": "uuid",
  "primary_provider": "nvidia",
  "fallback_provider": "ollama",
  "fallback_model": "codellama:34b",
  "reason": "primary_rate_limited",
  "authorised_by": "arthur",
  "capability_match_score": 0.85
}
```

---

## 8. SUPERVISOR & SYSTEM ENDPOINTS

### 8.1 Health Check (liveness)
```
GET /health
```
**Response:** `{"status": "healthy", "uptime_seconds": 3600, "version": "1.0.0"}`

### 8.2 Readiness Check (for orchestration)
```
GET /ready
```
**Response:** `{"ready": true, "checks": {"sqlite": true, "provider_registry": true, "queue": true}}`

### 8.3 Supervisor Status
```
GET /v1/status
```
**Response:**
```json
{
  "supervisor": {
    "status": "running",
    "pid": 12345,
    "uptime_seconds": 3600,
    "version": "1.0.0",
    "started_at": "2026-12-14T11:00:00Z"
  },
  "providers": {
    "total": 2,
    "healthy": 1,
    "degraded": 0,
    "rate_limited": 1,
    "unavailable": 0
  },
  "tasks": {
    "queued": 5,
    "running": 2,
    "completed": 10,
    "failed": 1,
    "awaiting_recovery": 0
  },
  "bridges": {
    "opencode": {"port": 4100, "status": "reachable", "last_check": "2026-12-14T11:59:00Z"},
    "aider": {"port": 4101, "status": "reachable", "last_check": "2026-12-14T11:59:00Z"},
    "pi": {"port": 4102, "status": "reachable", "last_check": "2026-12-14T11:59:00Z"},
    "deepseek": {"port": 4103, "status": "reachable", "last_check": "2026-12-14T11:59:00Z"}
  },
  "degraded_mode": false,
  "last_429_incident": "2026-12-14T11:59:30Z"
}
```

### 8.4 Degraded Mode Control
```
GET /v1/degraded-mode
POST /v1/degraded-mode
```
**POST Request:**
```json
{
  "enabled": true,
  "reason": "all_providers_unavailable"
}
```
**Response:** Current degraded mode state

---

## 9. CONTROL CENTRE INTEGRATION ENDPOINTS

### 9.1 LIFELINE Dashboard Data (for port 4110)
```
GET /v1/dashboard/lifeline
```
**Response:** Aggregated view combining provider health, task queue, fallback status, recovery history — optimised for Control Centre polling

### 9.2 Incident History
```
GET /v1/incidents?limit=50&since=2026-12-14T00:00:00Z
```
**Response:** List of rate-limit incidents, provider outages, bridge crashes, supervisor restarts, recovery actions

---

## 10. SQLITE SCHEMA (Reference)

```sql
-- Providers
CREATE TABLE providers (
    provider_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    endpoint TEXT NOT NULL,
    models TEXT NOT NULL, -- JSON array
    auth_configured BOOLEAN DEFAULT FALSE,
    capabilities TEXT NOT NULL, -- JSON array
    priority INTEGER DEFAULT 10,
    health TEXT DEFAULT 'unknown',
    rate_limit_remaining INTEGER,
    rate_limit_reset_at TIMESTAMP,
    rate_limit_limit INTEGER,
    rate_limit_window_seconds INTEGER,
    last_success TIMESTAMP,
    last_failure TIMESTAMP,
    cooldown_until TIMESTAMP,
    usage_today INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Rate limit events
CREATE TABLE rate_limit_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    provider_id TEXT NOT NULL,
    model TEXT,
    agent_id TEXT,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    http_status INTEGER,
    retry_after_header INTEGER,
    reset_header TEXT,
    response_body TEXT,
    is_quota_exhausted BOOLEAN DEFAULT FALSE,
    FOREIGN KEY (provider_id) REFERENCES providers(provider_id)
);

-- Tasks
CREATE TABLE tasks (
    task_id TEXT PRIMARY KEY,
    agent_id TEXT NOT NULL,
    project_id TEXT NOT NULL,
    description TEXT NOT NULL,
    priority TEXT DEFAULT 'normal',
    payload TEXT NOT NULL, -- JSON
    status TEXT DEFAULT 'queued',
    checkpoint TEXT, -- JSON
    files_modified TEXT, -- JSON array
    pending_actions TEXT, -- JSON array
    failure_reason TEXT,
    recovery_status TEXT DEFAULT 'not_needed',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    last_checkpoint_at TIMESTAMP,
    retry_count INTEGER DEFAULT 0,
    max_retries INTEGER DEFAULT 3,
    version INTEGER DEFAULT 1 -- optimistic locking
);

-- Fallback decisions
CREATE TABLE fallback_decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL,
    primary_provider TEXT NOT NULL,
    fallback_provider TEXT NOT NULL,
    fallback_model TEXT NOT NULL,
    reason TEXT NOT NULL,
    authorised_by TEXT,
    capability_match_score REAL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Incidents
CREATE TABLE incidents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    type TEXT NOT NULL, -- rate_limit, provider_outage, bridge_crash, supervisor_restart
    severity TEXT NOT NULL, -- info, warning, critical
    provider_id TEXT,
    agent_id TEXT,
    description TEXT NOT NULL,
    details TEXT, -- JSON
    recovery_action TEXT,
    resolved BOOLEAN DEFAULT FALSE,
    resolved_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexes
CREATE INDEX idx_tasks_agent_status ON tasks(agent_id, status);
CREATE INDEX idx_tasks_project ON tasks(project_id);
CREATE INDEX idx_rate_limit_events_provider_time ON rate_limit_events(provider_id, timestamp);
CREATE INDEX idx_incidents_type_time ON incidents(type, created_at);
```

---

## 11. AUTHENTICATION & AUTHORISATION

- **No authentication** for local supervisor (localhost only, trusted environment)
- **Authorisation** for paid inference fallback: requires `authorised_by: "arthur"` in fallback decision
- **Rate limiting** on supervisor endpoints: 100 req/s per client IP (localhost)

---

## 12. VERSIONING & COMPATIBILITY

- **v1** = Current contract
- **Breaking changes** = new version path `/v2/`
- **Additive changes** (new optional fields, new endpoints) = same version
- **Deprecation** = 90-day notice via `Deprecation` header

---

## 13. IMPLEMENTATION PRIORITIES (Stage 1)

| Priority | Endpoints | Owner |
|----------|-----------|-------|
| P0 | `/health`, `/ready`, `/v1/status` | OpenCode |
| P0 | `/v1/providers` (GET), `/v1/providers/{id}/cooldown` | OpenCode |
| P0 | `/v1/tasks` (GET, POST), `/v1/tasks/{id}` (GET, PATCH) | OpenCode |
| P1 | `/v1/providers/{id}/rate-limit-event` (POST) | OpenCode |
| P1 | `/v1/fallback/options` (GET) | OpenCode + DeepSeek |
| P1 | `/v1/degraded-mode` (GET, POST) | Pi |
| P2 | `/v1/dashboard/lifeline` (GET) | Pi |
| P2 | `/v1/incidents` (GET) | OpenCode |

---

## 14. SIGNATURES

**Reviewed by:**
- Hermes (Chief PM): _________________ Date: __________
- OpenCode (Implementation): _________________ Date: __________
- Pi (Integration): _________________ Date: __________

**Approved by Arthur:** _________________ Date: __________

---

*End of API Contract — Ready for Stage 1 Implementation*