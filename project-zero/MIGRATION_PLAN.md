# PROJECT ZERO — Migration Plan (Dry-Run + Rollback)

**Status:** Draft — For review by OpenCode, Aider, Hermes  
**Date:** 2026-12-15  
**Authority:** Arthur's clarification 11.5 — "Perform a dry-run migration first"  
**Source:** PROJECT_ZERO_GAP_ANALYSIS.md gaps G1-G14

---

## 1. Migration Overview

Migrate memory storage from free-form Markdown files (current) to a central SQLite-based memory service (target). The migration uses a dual-mode bridge approach: bridges write to both the service and files during transition, with files as the fallback.

## 2. Migration Phases

### Phase 1: Dry-Run (No Data Changes)

**Objective:** Verify that the migration plan is sound before making changes.

**Steps:**
1. Inventory all existing memory files (org, project, agent, session)
2. Count records, estimate record volume
3. Verify SQLite WAL compatibility in the environment
4. Test database creation, schema, and basic CRUD operations
5. Verify all bridge files can be modified without breaking existing A2A communication
6. Test backup and restore procedures
7. Document any issues found

**Deliverable:** Dry-run report with record counts, compatibility results, and issue log

**Rollback:** None needed (read-only operations)

### Phase 2: Implement Memory Service

**Objective:** Build and test the central memory service.

**Steps:**
1. Implement Python asyncio daemon (port 4105)
2. Implement SQLite WAL schema (memory_records, sessions, events, versions, approvals, audit_history)
3. Implement REST API per API_CONTRACT.md
4. Implement optimistic locking and conflict detection
5. Implement backup and recovery
6. Implement health check endpoint
7. Write unit tests for all endpoints

**Deliverable:** Working memory service with passing tests

**Rollback:** Stop daemon, delete database file, revert to file-based memory

### Phase 3: Bridge Migration (Dual Mode)

**Objective:** Update all 4 A2A bridges to write through the memory service with file fallback.

**Steps:**
1. Update OpenCode bridge (port 4100)
2. Update Aider bridge (port 4101)
3. Update Pi bridge (port 4102)
4. Update DeepSeek bridge (port 4103)
5. Restart each bridge after update
6. Verify each bridge can write and read through the service
7. Verify file fallback works when service is down

**Deliverable:** All 4 bridges updated and restarted, dual-mode operational

**Rollback:** Revert to .bak bridge files, restart bridges

### Phase 4: Hermes Native Integration

**Objective:** Integrate Hermes's native memory (not via A2A bridge).

**Steps:**
1. Implement Hermes memory loading (org + project + agent)
2. Implement Hermes memory submission via REST API
3. Verify Hermes memory works independently of A2A bridges

**Deliverable:** Hermes native memory integration

**Rollback:** Hermes uses direct file reads/writes

### Phase 5: File-to-Service Migration

**Objective:** Migrate existing Markdown memory files into the SQLite service.

**Steps:**
1. Read all existing memory files
2. Parse front-matter and content
3. Insert records into SQLite with proper attribution
4. Create version history for each record
5. Verify record counts match source files
6. Mark original files as "migrated" (preserved as backups)

**Deliverable:** All existing memory records in SQLite service

**Rollback:** Original Markdown files preserved unchanged

### Phase 6: Cutover to Service-Only

**Objective:** Make SQLite the authoritative store; files become read-only backups.

**Steps:**
1. Verify all records migrated successfully
2. Verify all bridges read from service first
3. Verify file fallback still works for emergency
4. Disable direct file writes from bridges
5. Update bridges to mark files as "archived"

**Deliverable:** Service-only memory writes, files as backup

**Rollback:** Re-enable file writes, restore from backup files

### Phase 7: Control Centre Integration

**Objective:** Add memory management to the Control Centre dashboard (port 4110).

**Steps:**
1. Add memory health indicators
2. Add agent memory-loading status
3. Add pending approvals queue
4. Add conflict management UI
5. Add audit history
6. Add backup status and storage usage

**Deliverable:** Control Centre memory management section

**Rollback:** Control Centre continues without memory section

## 3. Database Schema

```sql
CREATE TABLE memory_records (
    record_id TEXT PRIMARY KEY,
    record_type TEXT NOT NULL,
    schema_version TEXT NOT NULL DEFAULT '1.0',
    org_id TEXT NOT NULL DEFAULT 'arthurcorp',
    project_id TEXT,
    agent_id TEXT,
    context_id TEXT,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    prev_version TEXT,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    approval_status TEXT NOT NULL DEFAULT 'pending',
    approved_by TEXT,
    approved_at TEXT,
    tags TEXT, -- JSON array
    source TEXT NOT NULL,
    confidence TEXT NOT NULL DEFAULT 'confirmed'
);

CREATE TABLE sessions (
    context_id TEXT PRIMARY KEY,
    agent_id TEXT NOT NULL,
    project_id TEXT,
    title TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active'
);

CREATE TABLE events (
    event_id TEXT PRIMARY KEY,
    context_id TEXT,
    event_type TEXT NOT NULL,
    agent_id TEXT,
    project_id TEXT,
    description TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    record_id TEXT -- reference to memory_records
);

CREATE TABLE versions (
    version_id TEXT PRIMARY KEY,
    record_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    content_hash TEXT NOT NULL,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    change_summary TEXT
);

CREATE TABLE approvals (
    approval_id TEXT PRIMARY KEY,
    record_id TEXT NOT NULL,
    approval_status TEXT NOT NULL,
    approved_by TEXT,
    approved_at TEXT,
    notes TEXT
);

CREATE TABLE audit_history (
    audit_id TEXT PRIMARY KEY,
    record_id TEXT NOT NULL,
    action TEXT NOT NULL,
    performed_by TEXT NOT NULL,
    performed_at TEXT NOT NULL,
    details TEXT
);

-- Indexes for performance
CREATE INDEX idx_records_project ON memory_records(project_id);
CREATE INDEX idx_records_agent ON memory_records(agent_id);
CREATE INDEX idx_records_type ON memory_records(record_type);
CREATE INDEX idx_records_status ON memory_records(status);
CREATE INDEX idx_records_approval ON memory_records(approval_status);
CREATE INDEX idx_events_context ON events(context_id);
CREATE INDEX idx_versions_record ON versions(record_id);
```

## 4. Backup Strategy

- **Automatic:** SQLite WAL checkpoint on each write
- **Periodic:** Daily tarball of database + WAL files
- **Manual:** `arthurcorp-memory-audit --backup` command
- **Restore:** Stop service, replace database files, restart service
- **Location:** `/root/ai-workspace/backups/memory-service/`

## 5. Rollback Procedures

### Rollback Phase 2 (Service Implementation)
- Stop memory service daemon
- Delete `/root/ai-workspace/project-zero/memory.db` (and WAL/SHM)
- Bridges continue using file-based memory (unchanged .bak files)

### Rollback Phase 3 (Bridge Migration)
- Copy .bak bridge files back to original locations
- Restart bridges
- Bridges use direct file reads/writes (pre-migration behavior)

### Rollback Phase 5 (File-to-Service Migration)
- Original Markdown files are preserved unchanged throughout
- Delete SQLite database
- Bridges revert to file-based reads

### Rollback Phase 6 (Cutover)
- Re-enable direct file writes in bridges
- Restart bridges
- Service remains available for read-only access

## 6. Verification Checklist

- [ ] Dry-run report completed
- [ ] Memory service starts and responds to health check
- [ ] All REST API endpoints return correct status codes
- [ ] Optimistic locking rejects stale writes (409 Conflict)
- [ ] Backup and restore procedures tested
- [ ] All 4 bridges restarted with dual-mode operation
- [ ] Bridge writes succeed through REST API
- [ ] Bridge file fallback works when service is down
- [ ] Hermes native memory integration works
- [ ] All existing Markdown records migrated to SQLite
- [ ] Record counts match between files and database
- [ ] Control Centre memory section displays correctly
- [ ] `arthurcorp-memory-audit` command runs and produces valid report

## 7. Rollback Decision Criteria

Abort migration and rollback if:
- Database corruption detected during dry-run
- Bridge restart fails after modification
- Record count mismatch > 0 after migration
- API error rate > 5% during testing
- Control Centre integration causes existing functionality to break
