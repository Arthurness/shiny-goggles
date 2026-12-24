# PROJECT ZERO — Stage 1 API Contract

**Status:** Draft — For review by OpenCode, Pi, Hermes  
**Date:** 2026-12-15  
**Authority:** Arthur's clarification 11.4 — "Define and document the API contract before implementation"  
**Port:** 4105 (LIFELINE supervisor occupies 4104)

---

## 1. Overview

The Central Memory Service is a Python asyncio daemon providing a REST API for CRUD operations on memory records. All agent memory operations go through this service after Stage 1 migration.

## 2. Base URL

```
http://127.0.0.1:4105/api/v1/
```

## 3. Memory Record Schema

All records use JSON with the following fields:

```json
{
  "record_id": "uuid-string",
  "record_type": "org_memory | project_memory | agent_memory | session_memory | event | decision | file_change",
  "schema_version": "1.0",
  "org_id": "arthurcorp",
  "project_id": "project-lifeline | project-zero | null",
  "agent_id": "hermes | opencode | aider | pi | deepseek-harness | null",
  "context_id": "uuid-string | null",
  "title": "string",
  "content": "string",
  "content_hash": "sha256-hex",
  "version": 1,
  "prev_version": "uuid-string | null",
  "created_by": "agent_id | user",
  "created_at": "ISO-8601 timestamp",
  "updated_at": "ISO-8601 timestamp",
  "status": "active | superseded | archived | pending_approval",
  "approval_status": "approved | pending | rejected | not_required",
  "approved_by": "hermes | user | null",
  "approved_at": "ISO-8601 timestamp | null",
  "tags": ["string"],
  "source": "agent_discovery | user_instruction | system_event | bridge_capture",
  "confidence": "confirmed | decision | recommendation | assumption | outdated"
}
```

## 4. API Endpoints

### 4.1 Write / Create Memory Record

```
POST /api/v1/memory/records
Content-Type: application/json
```

**Request:**
```json
{
  "record_type": "agent_memory",
  "project_id": "project-zero",
  "agent_id": "opencode",
  "title": "Task completed: health-check script",
  "content": "...",
  "tags": ["lifeline", "health-check"],
  "source": "agent_completion",
  "confidence": "confirmed"
}
```

**Response (201 Created):**
```json
{
  "record_id": "...",
  "version": 1,
  "status": "pending_approval",
  "approval_status": "pending",
  "created_at": "...",
  "message": "Record created. Pending Hermes approval."
}
```

### 4.2 Read Memory Record

```
GET /api/v1/memory/records/{record_id}
```

**Response (200 OK):**
Full memory record JSON.

### 4.3 Query Memory Records

```
GET /api/v1/memory/records?org_id={org}&project_id={project}&agent_id={agent}&record_type={type}&tag={tag}&status={status}
```

**Response (200 OK):**
```json
{
  "records": [...],
  "total": N,
  "page": 1,
  "page_size": 50
}
```

### 4.4 Search Memory Records (Full-text)

```
GET /api/v1/memory/search?q={query}&project_id={project}&limit={limit}
```

**Response (200 OK):**
```json
{
  "results": [
    {
      "record_id": "...",
      "title": "...",
      "snippet": "...",
      "relevance_score": 0.95
    }
  ]
}
```

### 4.5 Update Memory Record (Optimistic Locking)

```
PUT /api/v1/memory/records/{record_id}
Content-Type: application/json
If-Match: {version_number}
```

**Request:**
```json
{
  "content": "updated content",
  "updated_by": "opencode",
  "tags": ["updated"]
}
```

**Response (200 OK):** Updated record with incremented version.
**Response (409 Conflict):** Version mismatch — record was modified by another writer.

### 4.6 Create Session Record

```
POST /api/v1/sessions
```

**Request:**
```json
{
  "context_id": "uuid-string",
  "agent_id": "opencode",
  "project_id": "project-zero",
  "title": "Session title"
}
```

### 4.7 Get Session Memory

```
GET /api/v1/sessions/{context_id}
```

### 4.8 Get Memory History / Versions

```
GET /api/v1/memory/records/{record_id}/versions
```

### 4.9 Get Conflicts

```
GET /api/v1/memory/conflicts
```

**Response:** List of records with conflicting versions awaiting Hermes resolution.

### 4.10 Approval Workflow

```
POST /api/v1/memory/approvals/{record_id}
Content-Type: application/json
```

**Request:**
```json
{
  "approval_status": "approved | rejected",
  "approved_by": "hermes",
  "notes": "Approved for integration"
}
```

### 4.11 Health Check

```
GET /api/v1/health
```

**Response (200 OK):**
```json
{
  "status": "healthy",
  "service": "memory-service",
  "version": "1.0.0",
  "database": "sqlite-wal",
  "uptime_seconds": 1234
}
```

### 4.12 Statistics

```
GET /api/v1/stats
```

**Response:** Record counts, backup status, storage usage, pending approvals.

## 5. Concurrency Model

- Single-writer daemon: all writes go through one asyncio event loop
- Optimistic locking: version column incremented on each update
- If-Match header required for PUT requests
- 409 Conflict returned on version mismatch
- Retry with fresh read recommended on conflict

## 6. Authentication & Authorization

- No authentication for localhost-only service (Stage 1)
- Agent identity passed in request body (agent_id field)
- Hermes (hermes) has approval privileges
- Arthur (user) has full privileges

## 7. Error Responses

All errors return JSON:
```json
{
  "error": "error_code",
  "message": "human-readable description",
  "details": {...}
}
```

Common codes: `RECORD_NOT_FOUND`, `VERSION_CONFLICT`, `VALIDATION_ERROR`, `DATABASE_ERROR`, `UNAUTHORIZED`

## 8. Migration Compatibility

During Stage 1 migration, bridges operate in dual mode:
1. Attempt write through REST API
2. Fall back to direct file write if service unavailable
3. File writes are reconciled to the service on next sync

## 9. Open Questions for Review

- Port 4105 vs alternative?
- Any additional endpoints needed for Control Centre?
- Rate limiting on API endpoints?
- CORS configuration?
