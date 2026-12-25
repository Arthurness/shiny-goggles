# ARTHURCORP PROJECT MEMORY
## Active Project Tracking — Persistent Project State

**Version:** 1.0
**Last Updated:** 2026-12-14
**Authority:** This file tracks active project state. Update immediately when projects change. Hermes owns this file; agents report completion to Hermes for updates.

---

## 1. ACTIVE PROJECTS

### Project: ARTHURCORP PROJECT ZERO — Unified Memory & Knowledge System
- **Status:** IN_PROGRESS
- **Objective:** Build a reliable, permanent, unified memory system for the entire ARTHURCORP organisation with automatic capture, startup loading, shared synchronisation, backup/recovery, and Control Centre integration
- **Initiated:** 2026-12-14
- **Owner:** Hermes
- **Assigned Coworkers:** Hermes (PM/Integration), OpenCode (Infrastructure), Aider (Reliability), Pi (Agent Integration), DeepSeek Harness (QA/Reasoning)
- **Priority:** CRITICAL — Foundation for all future ARTHURCORP work
- **Specification:** Full requirements in Arthur's assignment (sections 1-12)

### Project: ARTHURCORP Memory Architecture Implementation (subsumed into PROJECT ZERO)
- **Status:** MERGED INTO PROJECT ZERO
- **Notes:** Previous memory architecture work is now part of the broader PROJECT ZERO scope

### Project: DeepSeek Harness A2A Integration
- **Status:** ✅ COMPLETED
- **Objective:** Integrate DeepSeek Harness as 5th ARTHURCORP coworker via A2A bridge
- **Initiated:** 2026-12-14
- **Owner:** Hermes
- **Completed:** 2026-12-14
- **Artifacts:** deepseek-a2a-bridge.py (port 4103), config.yaml registration, start-workshop.sh entry
- **Verification:** a2a_call successful, memory loading confirmed

---

## 2. CURRENT OBJECTIVES

| # | Objective | Status | Owner | Target |
|---|-----------|--------|-------|--------|
| 1 | Create central team memory (ARTHURCORP_TEAM_MEMORY.md) | ✅ DONE | Hermes | 2026-12-14 |
| 2 | Create individual agent memory files (5 agents) | ✅ DONE | Hermes | 2026-12-14 |
| 3 | Update OpenCode A2A bridge for memory loading | ✅ DONE | Pi | 2026-12-14 |
| 4 | Update Aider A2A bridge for memory loading | ✅ DONE | Pi | 2026-12-14 |
| 5 | Update Pi A2A bridge for memory loading | ✅ DONE | Pi | 2026-12-14 |
| 6 | Create project memory system (this file) | ✅ DONE | Hermes | 2026-12-14 |
| 7 | Verify memory loading works for each agent | 🔄 IN_PROGRESS | Hermes + all | 2026-12-14 |
| 8 | Report final memory configuration status | ⏳ PENDING | Hermes | 2026-12-14 |
| 9 | Create DeepSeek Harness A2A bridge | ✅ DONE | Hermes | 2026-12-14 |
| 10 | Register DeepSeek Harness in config.yaml | ✅ DONE | Hermes | 2026-12-14 |
| 11 | Add DeepSeek Harness to start-workshop.sh | ✅ DONE | Hermes | 2026-12-14 |
| 12 | Verify DeepSeek Harness integration | ✅ DONE | Hermes | 2026-12-14 |
| 13 | **PROJECT ZERO: Design unified memory architecture** | ✅ DONE | Hermes + DeepSeek | 2026-12-14 |
| 14 | **PROJECT ZERO: Implement central memory service (storage, retrieval, indexing, search)** | ⏳ PENDING | OpenCode | 2026-12-15 |
| 15 | **PROJECT ZERO: Implement reliability layer (backups, versioning, atomic writes, concurrency, recovery)** | ⏳ PENDING | Aider | 2026-12-15 |
| 16 | **PROJECT ZERO: Implement automatic startup memory loading for all 5 agents** | ⏳ PENDING | Pi | 2026-12-15 |
| 17 | **PROJECT ZERO: Implement automatic memory capture (events, decisions, changes)** | ⏳ PENDING | OpenCode + Pi | 2026-12-15 |
| 18 | **PROJECT ZERO: Implement shared knowledge synchronisation (conflict detection, version history, attribution)** | ⏳ PENDING | OpenCode + Aider | 2026-12-16 |
| 19 | **PROJECT ZERO: Implement project-specific memory isolation & sharing** | ⏳ PENDING | OpenCode | 2026-12-16 |
| 20 | **PROJECT ZERO: Build Control Centre Memory Management dashboard (port 4110)** | ⏳ PENDING | Pi | 2026-12-16 |
| 21 | **PROJECT ZERO: Implement arthurcorp-memory-audit command & continuous auditing** | ⏳ PENDING | DeepSeek Harness | 2026-12-16 |
| 22 | **PROJECT ZERO: Architecture review & weakness identification** | ✅ DONE | DeepSeek Harness | 2026-12-14 |
| 23 | **PROJECT ZERO: Design test cases & test memory persistence/retrieval/conflicts/recovery** | ⏳ PENDING | DeepSeek Harness | 2026-12-17 |
| 24 | **PROJECT ZERO: Run integration tests with all 5 actual agents** | ⏳ PENDING | Hermes + all | 2026-12-17 |
| 25 | **PROJECT ZERO: Technical documentation & final verification report** | ⏳ PENDING | Hermes | 2026-12-17 |
| 26 | **STAGE 0: Preserve and document existing memory architecture** | 🔄 IN_PROGRESS | Hermes | 2026-12-14 |
| 27 | **STAGE 0: Record autonomous memory philosophy in org memory** | ⏳ PENDING | Hermes | 2026-12-14 |
| 28 | **STAGE 0: Identify gaps between existing and approved design** | ⏳ PENDING | Hermes + all | 2026-12-14 |

---

## 3. ASSIGNED COWORKERS & CURRENT TASKS

### Hermes (Chief PM & Orchestrator)
- **Current:** Designing unified memory architecture (Task 13), coordinating PROJECT ZERO
- **Completed:** Central memory, individual memories, project memory, DeepSeek Harness integration

### Pi (Lightweight Coding & Technical Specialist)
- **Current:** Awaiting bridge restart task; assigned Task 16 (startup loading) and Task 20 (dashboard)
- **Completed:** Updated all three A2A bridges (OpenCode, Aider, Pi) to load memory files

### OpenCode (Primary Software Development Specialist)
- **Current:** Awaiting Task 14 (central memory service) and Task 17 (auto-capture) & Task 19 (project memory)
- **Completed:** None yet for this project

### Aider (Code Editing, Refactoring & Git Specialist)
- **Current:** Awaiting Task 15 (reliability layer) and Task 18 (sync/conflict detection)
- **Completed:** None yet for this project

### DeepSeek Harness (Reasoning & Specialist Development Agent)
- **Status:** ✅ CONFIGURED & VERIFIED
- **Endpoint:** http://127.0.0.1:4103 (A2A bridge active)
- **Current:** Assigned Task 21 (audit system), Task 22 (architecture review), Task 23 (test design)
- **Completed:** Bridge created, registered, added to startup, tested successfully

---

## 4. COMPLETED WORK

| Date | Task | Agent | Artifacts |
|------|------|-------|-----------|
| 2026-12-14 | Central team memory created | Hermes | `/root/ai-workspace/ARTHURCORP_TEAM_MEMORY.md` |
| 2026-12-14 | Individual memory: Hermes | Hermes | `/root/ai-workspace/memory/agent-hermes.md` |
| 2026-12-14 | Individual memory: OpenCode | Hermes | `/root/ai-workspace/memory/agent-opencode.md` |
| 2026-12-14 | Individual memory: Aider | Hermes | `/root/ai-workspace/memory/agent-aider.md` |
| 2026-12-14 | Individual memory: Pi | Hermes | `/root/ai-workspace/memory/agent-pi.md` |
| 2026-12-14 | Individual memory: DeepSeek Harness | Hermes | `/root/ai-workspace/memory/agent-deepseek-harness.md` |
| 2026-12-14 | OpenCode bridge updated | Pi | `/root/ai-workspace/opencode-a2a-bridge.py` |
| 2026-12-14 | Aider bridge updated | Pi | `/root/ai-workspace/aider-a2a-bridge.py` |
| 2026-12-14 | Pi bridge updated | Pi | `/root/ai-workspace/pi-a2a-bridge.py` |
| 2026-12-14 | Project memory created | Hermes | `/root/ai-workspace/PROJECT_MEMORY.md` |
| 2026-12-14 | DeepSeek Harness bridge created | Hermes | `/root/ai-workspace/deepseek-a2a-bridge.py` |
| 2026-12-14 | DeepSeek Harness registered in config.yaml | Hermes | `/root/.hermes/config.yaml` |
| 2026-12-14 | DeepSeek Harness added to start-workshop.sh | Hermes | `/root/ai-workspace/start-workshop.sh` |
| 2026-12-14 | DeepSeek Harness verified via a2a_call | Hermes | Functional A2A endpoint at 4103 |
| 2026-12-14 | PROJECT ZERO architecture review | DeepSeek Harness | Comprehensive review (see A2A conversation ctx-4af10311ac65473d) |

---

## 5. OUTSTANDING TASKS

| Task | Blocking | Assigned | Notes |
|------|----------|----------|-------|
| Restart all A2A bridges to pick up memory changes | None | Pi / Workshop script | Run `start-workshop.sh` or restart individually |
| Test OpenCode memory loading | Bridge restart | Hermes + OpenCode | Send test task, verify memory in response |
| Test Aider memory loading | Bridge restart | Hermes + Aider | Send test task, verify memory in response |
| Test Pi memory loading | Bridge restart | Hermes + Pi | Send test task, verify memory in response |
| Add project memory loading to bridges | Bridge updates | Pi | Prepend PROJECT_MEMORY.md on every task |
| Verify Hermes native memory loading | None | Hermes | Confirm MEMORY.md + SOUL.md + .hermes.md work |

---

## 6. TECHNICAL DECISIONS

| Date | Decision | Context | Alternatives Considered |
|------|----------|---------|------------------------|
| 2026-12-14 | Memory files loaded at request time (not cached) | Ensures latest version always used | Cache at startup with invalidation — rejected for simplicity |
| 2026-12-14 | Central + Individual memory prepended (not PROJECT_MEMORY) | Project memory changes frequently; agents get it via Hermes context | Include PROJECT_MEMORY.md in bridge prepend — deferred |
| 2026-12-14 | Separate memory files per agent | Each agent needs own identity + full org knowledge | Single shared file — rejected (agents need role-specific context) |
| 2026-12-14 | A2A bridges modified in-place | Preserves existing configuration | New bridge files — rejected (unnecessary duplication) |
| 2026-12-14 | SQLite (WAL mode) for memory service storage | ACID, atomic writes, concurrency, FTS5, zero-config, single file | PostgreSQL (overkill), Redis (not durable), Flat files (no concurrency) |
| 2026-12-14 | Single-writer memory daemon (port 4104) for atomic updates | Eliminates regex race conditions; agents send update requests | File locking (fcntl) — rejected (complex, platform-dependent) |
| 2026-12-14 | Dual-mode bridges (service primary, file fallback) for safe migration | Eliminates regex race conditions | Big-bang migration — rejected (high breakage risk) |
| 2026-12-14 | Optimistic locking via version column for conflict detection | Simple, works with SQLite; rejects stale writes | CRDT/merge — rejected (over-engineered); Last-writer-wins — rejected (data loss) |

---

## 7. ARCHITECTURAL DECISIONS — RESOLVED (Arthur Approved 2026-12-14)

| ID | Decision | Approved Choice | Status |
|----|----------|-----------------|--------|
| **D1** | Project memory writers | B — Agents submit updates through memory service; Hermes supervises approvals via Control Centre | ✅ RESOLVED |
| **D2** | Project memory loading | A — Every A2A bridge loads organisation, project and individual agent memory | ✅ RESOLVED |
| **D3** | Session memory scope | A — Per A2A context_id | ✅ RESOLVED |
| **D4** | Shared knowledge | B — Project memory plus extracted decisions, facts and reusable patterns | ✅ RESOLVED |
| **D5** | Conflict resolution | B — Optimistic locking with conflict visibility and Hermes resolution | ✅ RESOLVED |
| **D6** | Control Centre protocol | A — REST API | ✅ RESOLVED |
| **D7** | Memory daemon language | A — Python asyncio | ✅ RESOLVED |
| **D8** | Initial event capture | C — Hermes-delegated tasks and explicit MEMORY_UPDATE blocks | ✅ RESOLVED |

---

## 8. ARCHITECTURE REVIEW FINDINGS (DeepSeek Harness - Task 22)

### Critical Contradictions Identified (Now Resolved by D1-D8)

| ID | Contradiction | Severity | Resolution |
|----|---------------|----------|------------|
| **C1** | "Automatic memory capture" vs "Only Hermes writes project memory" | 🔴 CRITICAL | **Resolved by D1** — Agents submit via service; Hermes supervises |
| **C2** | "Mandatory startup loading" vs "Project memory via Hermes context only" | 🟠 HIGH | **Resolved by D2** — Bridges load all 3 layers |
| **C3** | "Shared knowledge sync" vs "Individual files (no shared surface)" | 🟠 HIGH | **Resolved by D4** — Shared knowledge = project memory + extracted facts via service |
| **C4** | "Four-layer architecture" vs "Bridges only load 2 layers" | 🟠 HIGH | **Resolved by D2** — Bridges load org, project, agent layers |
| **C5** | "Atomic writes, concurrency" vs "Regex update is NOT atomic" | 🔴 CRITICAL | **Resolved by SQLite WAL + single-writer daemon** |

---

## 9. IMPLEMENTATION RISKS (from Architecture Review)

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| **R1: Concurrency corruption** | HIGH | CRITICAL | Single-writer daemon + optimistic locking |
| **R2: Bridge migration breakage** | HIGH | HIGH | Dual-mode bridges with file fallback |
| **R3: Context window explosion** | MEDIUM | HIGH | Summarisation service; selective loading; RAG |
| **R4: Event capture completeness** | HIGH | MEDIUM | Bridge-level interception + Hermes capture |
| **R5: Control Centre integration unknown** | HIGH | HIGH | Define minimal REST contract first |
| **R6: Audit "real verification" ambiguity** | MEDIUM | MEDIUM | Define audit checks as executable tests |

---

## 10. IMPLEMENTATION PHASING (Arthur-Approved Roadmap)

| Stage | Tasks | Dependencies | Owner | Target |
|-------|-------|--------------|-------|--------|
| **Stage 0: Preserve & Document** | 1. Back up all existing memory files and configs<br>2. Inspect current memory architecture<br>3. Document existing A2A integrations<br>4. Update PROJECT_MEMORY.md with approved decisions<br>5. Record autonomous memory philosophy in org memory<br>6. Identify gaps between existing and approved design | Decisions D1-D8 | Hermes + all | 2026-12-14 |
| **Stage 1: Core Memory Service** | 1. Implement Python asyncio memory daemon (port 4104)<br>2. Implement REST API<br>3. Establish structured memory records<br>4. Implement validation, attribution, versioning<br>5. Establish reliable persistence | Stage 0 | OpenCode | 2026-12-15 |
| **Stage 2: Reliability & Synchronisation** | 1. Implement atomic writes<br>2. Implement optimistic locking<br>3. Implement conflict detection<br>4. Implement backups and rollback<br>5. Implement recovery and integrity checks | Stage 1 | Aider | 2026-12-15 |
| **Stage 3: Agent Integration** | 1. Integrate all five coworkers<br>2. Load all 3 memory layers through every A2A bridge<br>3. Implement per-context session memory<br>4. Implement automatic memory submission<br>5. Verify memory loading on startup | Stage 1, 2 | Pi | 2026-12-16 |
| **Stage 4: Autonomous Memory Governance** | 1. Implement policy-based approvals<br>2. Implement Hermes approval/conflict-resolution workflow<br>3. Preserve rejected and pending updates<br>4. Implement shared knowledge extraction<br>5. Reduce unnecessary manual intervention | Stage 2, 3 | OpenCode + Aider | 2026-12-16 |
| **Stage 5: Control Centre** | 1. Add memory health indicators<br>2. Add agent memory-loading status<br>3. Add pending approvals<br>4. Add conflict management<br>5. Add synchronisation status<br>6. Add audit history<br>7. Add backup and recovery status | Stage 1, 4 | Pi | 2026-12-17 |
| **Stage 6: Independent Verification** | 1. Pi: compatibility and operational tests<br>2. Aider: reliability and concurrency verification<br>3. OpenCode: service functionality verification<br>4. DeepSeek: independent architecture & requirements audit<br>5. Hermes: consolidate results, final report | All stages | All | 2026-12-17 |

---

## 11. BLOCKERS & HANDOVERS

### Active Blockers

1. **A2A bridges not restarted** — Changes to bridge files won't take effect until bridges are restarted
   - *Resolution:* Restart via `start-workshop.sh` or individual process restart
   - *Owner:* Pi / Workshop operator

2. **Critical architectural decisions D1-D8 unresolved** — Implementation cannot proceed without owner decisions
   - *Resolution:* Arthur must decide on D1-D8 (see Section 7)
   - *Owner:* Arthur (final authority), Hermes (recommendations)

3. **Control Centre API contract undefined** — Dashboard integration blocked
   - *Resolution:* Define minimal REST contract with Pi before P4
   - *Owner:* Hermes + Pi

### Completed Handovers
- Pi → Hermes: Bridge updates complete, ready for restart and verification
- DeepSeek Harness → Hermes: Architecture review complete, decisions D1-D8 identified

---

## 10. MEMORY AUDIT SPECIFICATION (Section 12)

**Mandatory deliverable:** `arthurcorp-memory-audit` command

### Audit Checks (Real Verification, Not Config Checks)

| Check | Description | Verification Method |
|-------|-------------|---------------------|
| 1. Organisation memory | Exists, readable, integrity OK | Read file + checksum |
| 2. Project memory stores | All exist, accessible | Open each SQLite DB |
| 3. Agent individual memory | All 5 agents have stores | Check DB rows per agent |
| 4. Agent memory loaded | Current session loaded required layers | Query session table for load confirmations |
| 5. Startup hooks | Installed and functioning | Test bridge restart + load |
| 6. Shared retrieval | Works across agents | Cross-agent query test |
| 7. Shared writes | Agents can write to shared memory | Write + read-back test |
| 8. Event indexing | Recent events indexed | FTS query on events table |
| 9. No pending updates | No stuck update queue | Check update queue table |
| 10. No hidden conflicts | No unresolved version conflicts | Query conflicts view |
| 11. Backup integrity | Backups exist, checksums valid | Restore test to temp + verify |
| 12. Historical retrieval | Can query past versions | Version history query |
| 13. Version history accessible | Full audit trail readable | Query memory_versions table |
| 14. Sync functioning | Cross-agent consistency | Consistency check query |
| 15. Dashboard accuracy | Control Centre reflects audit | Compare dashboard vs DB |

### Audit Output Format

```
ARTHURCORP MEMORY AUDIT

Organisation memory: HEALTHY
Project memory: HEALTHY

Hermes: LOADED
OpenCode: LOADED
Aider: LOADED
Pi: LOADED
DeepSeek Harness: LOADED

Startup hooks: VERIFIED
Shared retrieval: VERIFIED
Shared writes: VERIFIED
Memory indexing: VERIFIED
Last synchronisation: TIMESTAMP
Pending updates: 0
Backup integrity: VERIFIED
Historical retrieval: VERIFIED
Unresolved conflicts: 0

Overall result: PASS
```

### Status Codes
- **PASS** — verified and functioning
- **WARNING** — functioning with outstanding issues
- **FAIL** — tested and not functioning
- **UNAVAILABLE** — could not be tested (agent offline)
- **NOT CONFIGURED** — required component missing

### Continuous Auditing
- Lightweight audit on agent startup (checks 1-5)
- Full audit on demand (`arthurcorp-memory-audit`)
- Scheduled: integrity + backup every 6 hours (cron)
- Results recorded in `audit_history` table
- Latest status displayed in Control Centre
- Hermes alerted if agent stops loading memory correctly