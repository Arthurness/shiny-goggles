# SECURITY REVIEW — PROJECT LIFELINE Stage 2
## Rate-Limit Code Security Assessment

**Date:** 2026-12-15  
**Reviewer:** DeepSeek Harness (Reasoning & Specialist Development Agent)  
**Scope:** Security review of supervisor.py, API_CONTRACT.md, and Stage 2 design requirements

---

## EXECUTIVE SUMMARY

The Stage 1 supervisor implementation (`supervisor.py`) demonstrates **good security hygiene** for a local-only system:
- ✅ No authentication (by design — localhost only, trusted environment)
- ✅ No API keys stored in database or logs
- ✅ Structured error responses without sensitive data leakage
- ✅ Input validation on JSON payloads
- ✅ SQLite parameterized queries (no SQL injection)

**However, several security considerations require attention before Stage 2 implementation and especially before Stage 3 (fallback providers with paid inference).**

---

## 1. API KEY & SECRET MANAGEMENT

### 1.1 Current State

| Component | API Key Handling | Risk |
|-----------|------------------|------|
| **Supervisor (port 4104)** | No API keys — only monitors provider health via HTTP HEAD | ✅ None |
| **Provider Registry** | `auth_configured: true` flag only; no keys stored | ✅ None |
| **Rate-Limit Events** | Records HTTP status, headers, response body — **no auth headers** | ✅ None |
| **Bridges (4100-4103)** | **External to supervisor** — keys in bridge configs | ⚠️ Bridge responsibility |

### 1.2 Historical Issues (Resolved)

| Issue | Location | Resolution |
|-------|----------|------------|
| Hardcoded NVIDIA API key | `deepseek-a2a-bridge.py:19` | **FIXED** (LIFELINE L1) — now uses env var |
| API key in subprocess env | `aider-a2a-bridge.py` | **FIXED** (LIFELINE L2) — reads from config at request time |
| Password file at import | `opencode-a2a-bridge.py` | **FIXED** — graceful degradation if missing |

### 1.3 Stage 2 Requirements
- **No API keys in Stage 2 code** — rate-limit detection, circuit breaker, retry scheduler, recovery detector are pure logic
- **No credential bypass** — circuit breaker must not allow skipping auth
- **No quota evasion** — retry scheduler must respect `Retry-After`, not forge headers

### 1.4 Stage 3+ Considerations (Fallback Providers)
When fallback providers are added (Ollama, paid APIs):
```python
# Required: Secure credential storage
class CredentialManager:
    def __init__(self):
        # Option 1: OS keyring (Linux: secret-service, macOS: Keychain)
        # Option 2: Encrypted SQLite column (Fernet/AES-GCM)
        # Option 3: External secret manager (HashiCorp Vault, AWS Secrets Manager)
        # Option 4: File with 600 perms (current pattern) — least secure
        pass
    
    def get_credential(self, provider_id: str) -> Optional[str]: ...
    def set_credential(self, provider_id: str, credential: str): ...
    def rotate_credential(self, provider_id: str, new_credential: str): ...
```

**Recommendation:** Use OS keyring for local providers; encrypted DB column for cloud providers. Never log credentials.

---

## 2. INPUT VALIDATION

### 2.1 Current Validation (supervisor.py)

| Endpoint | Validation | Gap |
|----------|------------|-----|
| `POST /v1/providers/{id}/rate-limit-event` | JSON parse, `.get()` with defaults | No schema validation; accepts extra fields |
| `POST /v1/tasks` | JSON parse, required fields via `.get()` | No type validation; `priority` not constrained |
| `POST /v1/fallback/decision` | JSON parse | No authorisation verification |
| `POST /v1/degraded-mode` | JSON parse | No authentication (by design) |

### 2.2 Validation Gaps

```python
# Example: Current rate-limit-event handler (lines 1143-1155)
def do_POST(self):
    ...
    if path.startswith("/v1/providers/") and path.endswith("/rate-limit-event"):
        provider_id = path.split("/")[3]
        result = self.supervisor.provider_manager.record_rate_limit_event(
            provider_id,
            data.get("model"),                    # No validation
            data.get("agent_id", "unknown"),      # No validation
            data.get("http_status", 429),         # No range check
            data.get("retry_after_header"),       # No type check
            data.get("reset_header"),             # No format check
            data.get("response_body", ""),        # No size limit
            data.get("is_quota_exhausted", False) # No type check
        )
```

**Vulnerabilities:**
1. **No request size limit** — `Content-Length` read without max (DoS via large body)
2. **No schema validation** — Extra fields silently accepted
3. **No type coercion** — String `"429"` vs int `429` may cause issues
4. **No rate limiting on supervisor API** — Can be flooded

### 2.3 Recommended Validation (Stage 2)

```python
from pydantic import BaseModel, Field, validator
from typing import Optional

class RateLimitEventRequest(BaseModel):
    model: Optional[str] = Field(None, max_length=100)
    agent_id: str = Field(..., max_length=50, pattern=r'^[a-z0-9-]+$')
    http_status: int = Field(..., ge=400, le=599)
    retry_after_header: Optional[int] = Field(None, ge=0, le=86400)
    reset_header: Optional[str] = Field(None, max_length=50)
    response_body: str = Field("", max_length=10000)  # Truncate
    is_quota_exhausted: bool = False

    @validator('reset_header')
    def validate_reset_header(cls, v):
        if v:
            # Validate ISO 8601 or HTTP-date format
            pass
        return v

class TaskEnqueueRequest(BaseModel):
    agent_id: str = Field(..., pattern=r'^[a-z0-9-]+$')
    project_id: str = Field(..., max_length=100)
    description: str = Field(..., max_length=500)
    payload: dict = Field(..., max_size=100000)  # Custom validator
    priority: str = Field("normal", pattern=r'^(low|normal|high|critical)$')
    max_retries: int = Field(3, ge=0, le=10)
    idempotency_key: Optional[str] = Field(None, max_length=100)
```

**Implementation:** Add Pydantic or similar validation library; validate at handler entry.

---

## 3. RATE-LIMIT EVENT DATA LEAKAGE

### 3.1 What's Recorded (supervisor.py lines 339-356, 384-390)

```python
# rate_limit_events table
INSERT INTO rate_limit_events 
(provider_id, model, agent_id, http_status, retry_after_header, 
 reset_header, response_body, is_quota_exhausted)
VALUES (?, ?, ?, ?, ?, ?, ?, ?)

# incidents table details JSON
json.dumps({
    "model": model,
    "http_status": http_status,
    "retry_after": retry_after,
    "reset_header": reset_header,
    "is_quota_exhausted": is_quota_exhausted,
})
```

### 3.2 Data Sensitivity Analysis

| Field | Sensitivity | Risk | Mitigation |
|-------|-------------|------|------------|
| `provider_id` | Low | None | ✅ Safe |
| `model` | Low | None | ✅ Safe |
| `agent_id` | Low | Internal topology | ✅ Acceptable |
| `http_status` | Low | None | ✅ Safe |
| `retry_after_header` | Low | None | ✅ Safe |
| `reset_header` | Low | May contain timestamp | ✅ Safe |
| `response_body` | **HIGH** | **May contain error details, stack traces, internal paths** | ⚠️ **TRUNCATE & SANITIZE** |
| `is_quota_exhausted` | Low | Business info | ✅ Acceptable |

### 3.3 Response Body Risk

**NVIDIA 429 response example:**
```json
{
  "error": {
    "message": "Rate limit exceeded for model nvidia/nemotron-3-ultra-550b-a55b",
    "type": "rate_limit_exceeded",
    "param": "model",
    "code": "rate_limit"
  }
}
```

**Risk:** Low for NVIDIA, but other providers may return:
- Internal server paths
- Stack traces
- Request IDs that correlate with external logs
- Partial prompts in error messages

### 3.4 Mitigation (Required for Stage 2)

```python
def sanitize_response_body(body: str, max_len: int = 500) -> str:
    """Truncate and remove potentially sensitive data."""
    if not body:
        return ""
    
    # Truncate
    body = body[:max_len]
    
    # Remove common sensitive patterns
    import re
    patterns = [
        (r'"api[_-]?key"s*:\s*"[^"]*"', '"api_key": "***"'),
        (r'"authorization"s*:\s*"[^"]*"', '"authorization": "***"'),
        (r'Bearer\s+[A-Za-z0-9\-_]+', 'Bearer ***'),
        (r'[a-zA-Z0-9\-_]{32,}', '***'),  # Long tokens
    ]
    for pattern, replacement in patterns:
        body = re.sub(pattern, replacement, body, flags=re.IGNORECASE)
    
    return body

# In record_rate_limit_event:
sanitized_body = sanitize_response_body(response_body)
```

---

## 4. DATABASE SECURITY

### 4.1 SQLite Configuration (supervisor.py lines 196-198)

```python
conn.execute("PRAGMA journal_mode=WAL")
conn.execute("PRAGMA synchronous=NORMAL")
conn.execute("PRAGMA busy_timeout=5000")
```

**Assessment:**
- ✅ WAL mode: Better concurrency, no corruption on crash
- ✅ NORMAL synchronous: Balanced durability/performance
- ✅ busy_timeout: Prevents indefinite blocking

**Missing:**
- ❌ `PRAGMA page_size=4096` (default OK)
- ❌ `PRAGMA cipher` — No encryption at rest (acceptable for local-only)
- ❌ File permissions — Database file should be 600

### 4.2 File Permissions

```bash
# Recommended
chmod 600 /root/ai-workspace/project-lifeline/lifeline.db
chmod 600 /root/ai-workspace/project-lifeline/logs/supervisor.log
chmod 700 /root/ai-workspace/project-lifeline/logs/
```

### 4.3 SQL Injection

**Current:** All queries use parameterized statements (`?` placeholders)
```python
# ✅ Safe
self.db.execute(
    "UPDATE providers SET health = ? WHERE provider_id = ?",
    (health, provider_id)
)
```

**Assessment:** ✅ No SQL injection risk in current code.

---

## 5. NETWORK & COMMUNICATION SECURITY

### 5.1 Binding Address

```python
HOST = "127.0.0.1"  # Line 35
PORT = 4104
```

**Assessment:** ✅ Binds only to localhost — not exposed to network.

### 5.2 Outbound Connections

| Destination | Purpose | Auth | Risk |
|-------------|---------|------|------|
| `https://integrate.api.nvidia.com/v1` | Provider health check | None (HEAD request) | ✅ Low — no auth, read-only |
| Bridge agent-cards (ports 4100-4103) | Bridge health check | None | ✅ Low — localhost only |
| `proot-distro login ubuntu` | Hermes process check | User context | ⚠️ Subprocess execution |

### 5.3 Subprocess Risk (ProcessMonitor.check_hermes)

```python
# Lines 859-862
result = subprocess.run(
    ["proot-distro", "login", "ubuntu", "--", "bash", "-lc", "pgrep -af '[h]ermes gateway run'"],
    capture_output=True, text=True, timeout=5
)
```

**Risks:**
- Command injection if `proot-distro` path compromised
- Timeout prevents hang
- Runs as current user (not root)

**Mitigation:** ✅ Acceptable for local-only; use `shlex.quote` if any dynamic input added.

---

## 6. AUTHENTICATION & AUTHORISATION

### 6.1 Current Design (API_CONTRACT.md Section 11)

```
- No authentication for local supervisor (localhost only, trusted environment)
- Authorisation for paid inference fallback: requires authorised_by: "arthur" in fallback decision
- Rate limiting on supervisor endpoints: 100 req/s per client IP (localhost)
```

### 6.2 Gaps

| Gap | Risk | Mitigation |
|-----|------|------------|
| **No auth on supervisor API** | Any local process can control supervisor | Acceptable for localhost-only; document assumption |
| **`authorised_by` not verified** | Fallback decisions can be forged | Stage 3: Verify against authorised list |
| **No rate limiting on API** | DoS via flood | Implement token bucket per client IP |
| **No audit log for admin actions** | Degraded mode toggle, fallback decisions not fully audited | Add `admin_actions` table |

### 6.3 Stage 3+ Authorisation Model

```python
# Required for paid fallback providers
class AuthorisationManager:
    def __init__(self, db: Database):
        self.db = db
    
    def check_authorisation(self, action: str, requested_by: str, 
                           resource: str) -> bool:
        """
        Actions: 'fallback_paid', 'degraded_mode', 'provider_register'
        Resources: provider_id, model
        """
        # Arthur always authorised
        if requested_by == "arthur":
            return True
        
        # Hermes can authorise degraded mode
        if action == "degraded_mode" and requested_by == "hermes":
            return True
        
        # Check explicit grants
        row = self.db.fetchone(
            "SELECT 1 FROM authorisations WHERE action = ? AND principal = ? AND resource = ?",
            (action, requested_by, resource)
        )
        return bool(row)
```

---

## 7. LOGGING SECURITY

### 7.1 Current Logging (supervisor.py lines 64-72)

```python
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    handlers=[
        logging.FileHandler(LOG_DIR / "supervisor.log"),
        logging.StreamHandler(sys.stdout),
    ],
)
```

### 7.2 What Gets Logged

| Log Source | Content | Risk |
|------------|---------|------|
| HTTP access log (custom) | IP, method, path, status | ✅ Low — localhost only |
| `logger.info` in handler | Request details | ⚠️ May log request body |
| `logger.error` | Exception traces | ⚠️ May leak internal state |

### 7.3 Mitigation

```python
class SecureLogFilter(logging.Filter):
    """Filter sensitive data from log records."""
    
    SENSITIVE_PATTERNS = [
        (r'(api[_-]?key|authorization|bearer|token)[\s:=]+([^\s]+)', r'\1=***'),
        (r'[a-zA-Z0-9\-_]{32,}', '***'),
    ]
    
    def filter(self, record):
        msg = record.getMessage()
        for pattern, replacement in self.SENSITIVE_PATTERNS:
            msg = re.sub(pattern, replacement, msg, flags=re.IGNORECASE)
        record.msg = msg
        return True

# Add to handlers
for handler in logging.getLogger().handlers:
    handler.addFilter(SecureLogFilter())
```

---

## 8. STAGE 2 SPECIFIC SECURITY REQUIREMENTS

### 8.1 rate_limit_detector.py

```python
# Security requirements:
# 1. No credentials in detection logic
# 2. Sanitize response_body before storage
# 3. Validate all headers (Retry-After, X-RateLimit-*) — reject malformed
# 4. No external calls — pure parsing
# 5. Rate-limit the detector itself (prevent DoS via flood of 429 events)
```

### 8.2 circuit_breaker.py

```python
# Security requirements:
# 1. State persisted in DB — no secrets
# 2. Cannot be manipulated to bypass rate limits
# 3. Trip thresholds not configurable via API (prevent lowering)
# 4. Half-open probes respect provider auth
# 5. State transitions audited
```

### 8.3 retry_scheduler.py

```python
# Security requirements:
# 1. Must respect provider Retry-After — never shorter
# 2. Max retries enforced — cannot be bypassed
# 3. Jitter prevents synchronization attacks
# 4. No credential handling
# 5. Backoff calculation cannot be influenced by attacker
```

### 8.4 recovery_detector.py

```python
# Security requirements:
# 1. Health probes use HEAD (no body, no auth)
# 2. Probe frequency limited (not continuous)
# 3. Recovery only on successful probe — not on assumption
# 4. No credentials in probe logic
# 5. Transition logged for audit
```

---

## 9. COMPLIANCE CHECKLIST

| Requirement | Status | Notes |
|-------------|--------|-------|
| No API keys in supervisor code | ✅ PASS | Verified |
| No API keys in database | ✅ PASS | Verified |
| No API keys in logs | ✅ PASS | Verified (supervisor only) |
| Input validation on all endpoints | ⚠️ PARTIAL | Add Pydantic schemas |
| Response body sanitization | ❌ FAIL | Implement `sanitize_response_body()` |
| Request size limits | ❌ FAIL | Add max Content-Length |
| Rate limiting on API | ❌ FAIL | Add token bucket |
| File permissions (600) | ⚠️ UNVERIFIED | Set on deployment |
| SQL injection prevention | ✅ PASS | Parameterized queries |
| Localhost-only binding | ✅ PASS | 127.0.0.1 |
| Audit trail for admin actions | ⚠️ PARTIAL | Incidents table covers some |
| Authorisation for paid fallback | ⚠️ DESIGN | Not yet implemented |

---

## 10. RECOMMENDATIONS SUMMARY

### Immediate (Before Stage 2 Implementation)
1. **Add request size limit** — Reject bodies > 100KB
2. **Add input validation** — Pydantic schemas for all endpoints
3. **Sanitize response_body** — Truncate + pattern removal before storage
4. **Set file permissions** — `chmod 600 lifeline.db logs/*.log`

### Stage 2 Implementation
5. **Validate all headers** in `rate_limit_detector.py`
6. **Audit circuit breaker transitions** — Log to incidents table
7. **Enforce max retries** in `retry_scheduler.py` — Hardcoded max
8. **Limit probe frequency** in `recovery_detector.py` — Min 30s between probes

### Stage 3+ (Fallback Providers)
9. **Implement credential manager** — OS keyring + encrypted DB
10. **Verify authorisation** — Check `authorised_by` against policy
11. **Add admin action audit table** — `admin_actions` with timestamp, actor, action, resource
12. **Implement API rate limiting** — Token bucket per client IP

---

## 11. CONCLUSION

The Stage 1 supervisor code is **secure for its current scope** (local-only monitoring, no credentials). The primary security work for Stage 2 is **defensive**: input validation, response sanitization, and ensuring the new modules (detector, circuit breaker, scheduler, recovery) maintain the same security posture.

**No critical vulnerabilities found.** The design correctly avoids credential handling in the supervisor. The main risk is **future creep** when fallback providers with paid APIs are added — credential management and authorisation must be designed before Stage 3 implementation.

---

*End of Security Review*