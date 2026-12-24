#!/usr/bin/env python3
import json
import urllib.request
import uuid

prompt = """TASK FROM HERMES — PROJECT ZERO STAGE 1 — REAL WORK ASSIGNMENT

You are OpenCode, ARTHURCORP Primary Software Development Specialist.

TASK: Implement the central memory service daemon for PROJECT ZERO — the foundational recovery and continuity layer for ARTHURCORP.

DELIVERABLE: Create /root/ai-workspace/project-zero/memory_service/ with the complete memory service implementation.

The API contract and migration plan are already documented:
- /root/ai-workspace/project-zero/API_CONTRACT.md
- /root/ai-workspace/project-zero/MIGRATION_PLAN.md

You must implement exactly per these specifications.

IMPLEMENTATION REQUIREMENTS:

1. Memory Service Daemon (Python asyncio)
   - File: /root/ai-workspace/project-zero/memory_service/memory_service.py
   - Port: 4105 (LIFELINE supervisor uses 4104)
   - Single-writer asyncio event loop for all writes
   - Clean startup and shutdown with PID file
   - Health check endpoint

2. SQLite Database (WAL mode)
   - File: /root/ai-workspace/project-zero/memory_service/memory.db
   - Schema per MIGRATION_PLAN.md Section 3:
     * memory_records (record_id PK, record_type, project_id, agent_id, context_id, title, content, content_hash, version, prev_version, created_by, created_at, updated_at, status, approval_status, approved_by, approved_at, tags, source, confidence)
     * sessions (context_id PK, agent_id, project_id, title, created_at, updated_at, status)
     * events (event_id PK, context_id, event_type, agent_id, project_id, description, timestamp, record_id)
     * versions (version_id PK, record_id, version, content_hash, created_by, created_at, change_summary)
     * approvals (approval_id PK, record_id, approval_status, approved_by, approved_at, notes)
     * audit_history (audit_id PK, record_id, action, performed_by, performed_at, details)
   - WAL mode enabled
   - Parameterized queries only (no SQL injection)
   - Atomic transactions with rollback on error

3. REST API Endpoints (per API_CONTRACT.md):
   - GET /api/v1/health — Health check
   - GET /api/v1/stats — Statistics
   - POST /api/v1/memory/records — Create record
   - GET /api/v1/memory/records/{record_id} — Read record
   - GET /api/v1/memory/records — Query records (filter by org_id, project_id, agent_id, record_type, tag, status)
   - GET /api/v1/memory/search?q= — Full-text search
   - PUT /api/v1/memory/records/{record_id} — Update (optimistic locking with If-Match header)
   - GET /api/v1/memory/records/{record_id}/versions — Version history
   - GET /api/v1/memory/conflicts — Get conflicts
   - POST /api/v1/memory/approvals/{record_id} — Approve/reject
   - POST /api/v1/sessions — Create session
   - GET /api/v1/sessions/{context_id} — Get session

4. Concurrency & Safety:
   - Optimistic locking via version column
   - If-Match header required for PUT
   - 409 Conflict on version mismatch
   - All writes in asyncio single event loop (no concurrent write issues)
   - No API keys or credentials stored in memory records

5. Front-matter Schema for Markdown Files:
   - YAML front-matter with version, updated_by, timestamp, schema_version
   - Markdown body

6. Startup Script:
   - /root/ai-workspace/project-zero/memory_service/start-memory-service.sh
   - Starts daemon, writes PID file, health check
   - /root/ai-workspace/project-zero/memory_service/stop-memory-service.sh
   - Clean shutdown

7. Error Handling:
   - All errors return JSON with error code and message
   - Common codes: RECORD_NOT_FOUND, VERSION_CONFLICT, VALIDATION_ERROR, DATABASE_ERROR, UNAUTHORIZED
   - Proper HTTP status codes (200, 201, 400, 404, 409, 500)

8. Testing:
   - Write a test script that:
     * Starts the service
     * Creates a record
     * Reads it back
     * Updates it with optimistic locking
     * Verifies version increment
     * Tests conflict detection (simulate stale write)
     * Tests search
     * Tests health endpoint
     * Stops the service
   - All tests must pass

DELIVERABLE FILES:
- /root/ai-workspace/project-zero/memory_service/memory_service.py
- /root/ai-workspace/project-zero/memory_service/start-memory-service.sh
- /root/ai-workspace/project-zero/memory_service/stop-memory-service.sh
- /root/ai-workspace/project-zero/memory_service/test_memory_service.py
- /root/ai-workspace/project-zero/memory_service/memory.db (created on first run)

Do NOT use any NVIDIA API or external inference. This is pure local Python + SQLite.

Write all files directly. Do not ask for clarification. Report what was created and verify the service starts and all tests pass."""

payload = {
    "jsonrpc": "2.0",
    "id": str(uuid.uuid4()),
    "params": {
        "message": {
            "messageId": str(uuid.uuid4()),
            "contextId": "project-zero-stage-1",
            "role": "USER",
            "parts": [{"text": prompt}]
        }
    }
}

data = json.dumps(payload).encode()
req = urllib.request.Request("http://127.0.0.1:4100/", data=data, headers={"Content-Type": "application/json"})
try:
    with urllib.request.urlopen(req, timeout=120) as r:
        body = json.loads(r.read().decode())
        print("OpenCode response:", json.dumps(body, indent=2)[:3000])
except Exception as e:
    print(f"OpenCode error: {e}")
    if hasattr(e, "read"):
        print(e.read().decode()[:500])
