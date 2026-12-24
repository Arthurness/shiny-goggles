# PROJECT ZERO STAGE 0 — Gap Analysis (Task 28)
**Prepared by:** DeepSeek Harness (Reasoning & Specialist Development Agent)
**Date:** 2026-12-14
**Status:** Draft for Hermes Review

---

## Executive Summary

This gap analysis compares the **CURRENT implementation** (5 A2A bridges with regex-based memory updates) against the **APPROVED DESIGN** (D1-D8 decisions by Arthur). The analysis identifies 4 preserved components, 14 critical gaps, 6 migration/rewrite items, and provides a risk-assessed implementation sequence for Stage 1.

**Overall Assessment:** The current system provides a working A2A foundation with basic memory loading, but the memory subsystem requires near-complete replacement to meet approved architecture. Risk is **HIGH** for data integrity without migration; **MEDIUM** for operational disruption during transition.

---

## 1. WHAT CURRENTLY WORKS — PRESERVE THESE

| # | Component | Description | Why Preserve |
|---|-----------|-------------|--------------|
| P1 | **A2A Bridge Infrastructure** | 4 bridges (OpenCode 4100, Aider 4101, Pi 4102, DeepSeek 4103) with agent cards, JSON-RPC SendMessage, context_id persistence | Proven inter-agent communication; Hermes can delegate; all agents reachable |
| P2 | **Central + Individual Memory Loading** | Bridges prepend `ARTHURCORP_TEAM_MEMORY.md` + `memory/agent-<name>.md` at request time (not cached) | Core memory philosophy implemented; agents receive org identity + individual context on every task |
| P3 | **MEMORY_UPDATE Pattern (Bridge-Level)** | Regex-based capture of `<<MEMORY_UPDATE>>` blocks in agent responses | Establishes the *concept* of agent-initiated memory updates; Hermes review workflow partially exists |
| P4 | **Shared Workspace & Git Repo** | `/root/ai-workspace` with git initialised; all agents have read/write | Foundation for file-based memory service storage; version control for memory files |

**Preservation Strategy:** Keep P1-P4 intact during migration. The memory service (D7) will *replace* P3's persistence mechanism but *reuse* P1's transport and P2's loading pattern.

---

## 2. GAPS — WHAT IS MISSING ENTIRELY

| # | Gap ID | Approved Design Ref | Missing Capability | Current State | Impact |
|---|--------|---------------------|-------------------|---------------|--------|
| G1 | **MEM-SVC-01** | D1, D7 | **Central Memory Service Daemon** (Python asyncio, port 4104) | Does not exist | **CRITICAL** — No atomic writes, no concurrency control, no approval workflow |
| G2 | **MEM-SVC-02** | D1, D5 | **Optimistic Locking / Version Column** | Regex overwrite (last-writer-wins) | **CRITICAL** — Data corruption risk under concurrent updates |
| G3 | **MEM-SVC-03** | D1 | **Hermes Approval Workflow** | Bridges write directly to files | **HIGH** — No supervision; Arthur's "Hermes supervises" mandate violated |
| G4 | **MEM-SVC-04** | D2 | **Project Memory Layer Loading** | Bridges load only org + agent memory | **HIGH** — Project context (architecture, decisions, milestones) invisible to agents |
| G5 | **MEM-SVC-05** | D3 | **Session Memory Layer** (per A2A context_id) | No session persistence | **MEDIUM** — Multi-turn context lost; handovers broken |
| G6 | **MEM-SVC-06** | D4 | **Shared Knowledge Extraction & Sync** | No extraction; no shared layer | **MEDIUM** — Decisions/facts/patterns not reusable across agents |
| G7 | **MEM-SVC-07** | D6 | **REST API for Control Centre** (port 4110) | Control Centre shows agent status only | **MEDIUM** — No memory management UI; Arthur/Hermes blind to memory state |
| G8 | **MEM-SVC-08** | D8 | **Automatic Event Capture** (Hermes tasks + MEMORY_UPDATE) | Manual only | **MEDIUM** — Memory philosophy violated; Arthur must remind agents |
| G9 | **MEM-SVC-09** | — | **Backup / Recovery System** | None | **HIGH** — Single point of failure; no disaster recovery |
| G10 | **MEM-SVC-10** | — | **Audit Command / CLI** | None | **MEDIUM** — No traceability; compliance/debugging impossible |
| G11 | **MEM-SVC-11** | — | **Conflict Detection & Visibility** | Silent overwrites | **CRITICAL** — Corrupted memory undetectable |
| G12 | **MEM-SVC-12** | — | **Memory File Schema / Validation** | Free-form markdown | **MEDIUM** — Inconsistent structure; parsing fragile |
| G13 | **MEM-SVC-13** | — | **Policy-Based Auto-Approval** | All updates manual | **LOW** — Hermes bottleneck for routine updates |
| G14 | **MEM-SVC-14** | — | **Memory Service Health / Monitoring** | None | **LOW** — No observability |

---

## 3. MIGRATION / REWRITE — WHAT MUST CHANGE

| # | Item | Current Implementation | Target Implementation | Migration Complexity |
|---|------|------------------------|----------------------|---------------------|
| M1 | **Bridge Memory Persistence** | Regex `<<MEMORY_UPDATE>>` → direct file write | HTTP POST to memory service (port 4104) with version + agent_id | **HIGH** — All 4 bridges need code changes; dual-mode (service + fallback) per D2 |
| M2 | **Bridge Memory Loading** | Load org + agent only | Load org + project + agent (3 layers) | **MEDIUM** — Bridge logic change; project memory file must exist |
| M3 | **Memory File Format** | Free-form markdown | Structured markdown with front-matter (version, updated_by, timestamp, schema) | **MEDIUM** — Migration script needed; validation in service |
| M4 | **Hermes Integration** | Receives MEMORY_UPDATE in bridge logs | Explicit approval API calls; conflict resolution UI | **HIGH** — Hermes workflow changes; Control Centre integration |
| M5 | **Control Centre** | Agent status display only | Memory management tabs: view, approve, audit, backup | **MEDIUM** — Frontend + REST API (D6) |
| M6 | **Session Memory Store** | None | SQLite table keyed by context_id; TTL cleanup | **MEDIUM** — New component; integrates with memory service |

---

## 4. RISK ASSESSMENT PER GAP

| Gap | Likelihood | Impact | Risk Level | Mitigation |
|-----|------------|--------|------------|------------|
| G1 (No Memory Service) | Certain | Data corruption, lost updates | **CRITICAL** | Build service first (Stage 1a); dual-mode bridges during transition |
| G2 (No Optimistic Locking) | Certain under concurrency | Silent data loss | **CRITICAL** | SQLite version column; reject stale writes in service |
| G3 (No Hermes Approval) | Certain | Policy violations, Arthur override needed | **HIGH** | Implement approval queue; Hermes reviews before commit |
| G4 (No Project Memory) | Certain | Agents lack project context | **HIGH** | Create PROJECT_MEMORY.md; update bridges to load it |
| G5 (No Session Memory) | Likely | Broken handovers, context loss | **MEDIUM** | Implement after core service; low initial TTL |
| G6 (No Shared Knowledge) | Likely | Duplicate work, inconsistent decisions | **MEDIUM** | Extraction pipeline in service; periodic Hermes review |
| G7 (No REST API) | Certain | No memory visibility/control | **MEDIUM** | Build alongside service; Control Centre consumes it |
| G8 (No Auto-Capture) | Certain | Memory philosophy violation | **MEDIUM** | Hook into Hermes task delegation + bridge MEMORY_UPDATE |
| G9 (No Backup) | Possible | Catastrophic loss | **HIGH** | Automated git commits + periodic tarballs; test restore |
| G10 (No Audit) | Possible | Untraceable changes | **MEDIUM** | Immutable append-only log in SQLite; CLI query tool |
| G11 (No Conflict Detection) | Certain under concurrency | Corrupted memory | **CRITICAL** | Version check in service; return conflict to Hermes |
| G12 (No Schema) | Likely | Parsing failures | **MEDIUM** | Front-matter schema; validation on write |
| G13 (No Auto-Approval) | Possible | Hermes overload | **LOW** | Policy engine later; manual first |
| G14 (No Monitoring) | Possible | Silent degradation | **LOW** | Health endpoint; Prometheus metrics later |

---

## 5. RECOMMENDED IMPLEMENTATION SEQUENCE (Stage 1)

### Phase 1a: Foundation — Memory Service Core (Week 1)
**Owner:** OpenCode (primary implementation)
**Dependencies:** None

| Task | Description | Acceptance Criteria |
|------|-------------|---------------------|
| 1a.1 | Create `memory-service/` project structure | `pyproject.toml`, `src/memory_service/`, tests |
| 1a.2 | Implement SQLite (WAL) schema: `memory_files`, `memory_versions`, `sessions`, `audit_log` | Migrations run; tables queryable |
| 1a.3 | Implement asyncio daemon on port 4104 with health endpoint | `GET /health` returns 200; service starts via `start-workshop.sh` |
| 1a.4 | Implement core API: `POST /memory/update`, `GET /memory/{layer}/{name}`, `POST /memory/approve` | Atomic writes with version check; returns conflict on stale version |
| 1a.5 | Implement optimistic locking (version column) | Concurrent updates rejected with 409; version increments on success |
| 1a.6 | Unit tests: concurrent writes, version conflicts, approval flow | >90% coverage; CI passes |

**Risk Mitigation:** Run alongside existing bridges (dual-mode). Bridges unchanged initially.

---

### Phase 1b: Bridge Migration — Dual-Mode Persistence (Week 1-2)
**Owner:** Aider (surgical editing across 4 bridges)
**Dependencies:** 1a.4 (API stable)

| Task | Description | Acceptance Criteria |
|------|-------------|---------------------|
| 1b.1 | Add memory service client to each bridge (configurable base URL) | Client retries; falls back to file write on service failure |
| 1b.2 | Modify `MEMORY_UPDATE` handler: POST to service + fallback | Updates succeed via service; file write only on service down |
| 1b.3 | Add project memory loading (D2): load `PROJECT_MEMORY.md` if exists | Bridge loads 3 files: org + project + agent |
| 1b.4 | Add front-matter validation on memory read | Invalid files logged; gracefully handled |
| 1b.5 | Integration test: all 4 bridges update memory via service | No regressions; A2A calls work; memory persists |

**Risk Mitigation:** Feature flag `MEMORY_SERVICE_ENABLED`; default OFF initially. Enable per-bridge after validation.

---

### Phase 1c: Project Memory & Session Layer (Week 2)
**Owner:** OpenCode (service) + Pi (reconnaissance/verification)
**Dependencies:** 1a, 1b

| Task | Description | Acceptance Criteria |
|------|-------------|---------------------|
| 1c.1 | Create initial `PROJECT_MEMORY.md` with PROJECT ZERO state | File exists; loaded by bridges; contains architecture decisions D1-D8 |
| 1c.2 | Implement session memory API: `POST /session/{context_id}`, `GET /session/{context_id}` | Context persists across turns; TTL 24h |
| 1c.3 | Hook session memory into bridge: auto-save context on each turn | Multi-turn conversations retain context |
| 1c.4 | Verify Pi can read/write session memory for reconnaissance tasks | Pi reports session continuity |

---

### Phase 1d: Hermes Approval & Control Centre (Week 2-3)
**Owner:** OpenCode (service API) + Aider (Control Centre frontend)
**Dependencies:** 1a, 1b

| Task | Description | Acceptance Criteria |
|------|-------------|---------------------|
| 1d.1 | Implement approval queue in memory service: `GET /approvals/pending`, `POST /approvals/{id}/approve` | Hermes sees pending updates; can approve/reject |
| 1d.2 | Add conflict detection endpoint: `GET /conflicts` | Lists version mismatches with diff |
| 1d.3 | Control Centre: Memory tab with view/approve/audit | Arthur/Hermes can see memory state; approve updates |
| 1d.4 | REST API spec (OpenAPI) for all memory endpoints | Documented; consumable by Control Centre |

---

### Phase 1e: Automatic Capture, Backup & Audit (Week 3)
**Owner:** OpenCode (service) + Pi (scripts)
**Dependencies:** 1a, 1d

| Task | Description | Acceptance Criteria |
|------|-------------|---------------------|
| 1e.1 | Auto-capture hook: Hermes task delegation → memory service event | Task assignments recorded automatically |
| 1e.2 | Auto-capture hook: MEMORY_UPDATE blocks → memory service event | Bridge updates create audit entries |
| 1e.3 | Backup system: hourly git commit + daily tarball to `/backups` | Restore tested; < 1hr RPO |
| 1e.4 | Audit CLI: `memory-audit --since --agent --layer` | Queryable history; JSON output |
| 1e.5 | Shared knowledge extraction: periodic job scans decisions/facts | `SHARED_KNOWLEDGE.md` updated; Hermes reviews |

---

### Phase 1f: Policy Auto-Approval & Monitoring (Week 3-4) — *Deferrable*
**Owner:** OpenCode
**Dependencies:** 1d

| Task | Description | Acceptance Criteria |
|------|-------------|---------------------|
| 1f.1 | Policy engine: auto-approve low-risk updates (typos, formatting) | Configurable rules; Hermes oversight |
| 1f.2 | Prometheus metrics: `/metrics` endpoint | Request latency, error rate, queue depth |
| 1f.3 | Health checks: memory file integrity, SQLite consistency | Alerts on corruption |

---

## 6. SEQUENCE SUMMARY — CRITICAL PATH

```
Week 1:  1a (Memory Service Core) ──────────────────────►
         1b (Bridge Migration) ◄────────────────────────┘  (parallel after 1a.4)

Week 2:  1c (Project/Session Memory) ──► 1d (Approval + Control Centre)

Week 3:  1e (Auto-Capture, Backup, Audit)

Week 4:  1f (Policy, Monitoring) — *Optional for Stage 1 MVP*
```

**Stage 1 MVP (End of Week 3):** Memory service running; all bridges using it; project memory loaded; Hermes approval working; Control Centre managing memory; backup/audit operational.

---

## 7. RESOURCE ALLOCATION RECOMMENDATION

| Agent | Primary Role in Stage 1 | Capacity |
|-------|------------------------|----------|
| **OpenCode** | Primary implementation: memory service, APIs, schemas | 100% (heavy implementation) |
| **Aider** | Bridge modifications (4 files), Control Centre frontend, git ops | 100% (surgical editing) |
| **Pi** | Verification scripts, test runs, reconnaissance, backup scripts | 50% (lightweight, parallel) |
| **DeepSeek** | Architecture review, conflict resolution, decision support | As needed (reasoning) |
| **Hermes** | Coordination, approval workflow design, integration testing | Orchestration |

---

## 8. OPEN QUESTIONS FOR HERMES / ARTHUR

1. **Project Memory Location:** Should `PROJECT_MEMORY.md` live in workspace root or `memory/` subdirectory?
2. **Session TTL:** 24 hours acceptable for A2A context_id sessions?
3. **Approval Threshold:** What constitutes "low-risk" for auto-approval (Phase 1f)?
4. **Backup Retention:** How many daily tarballs to retain? (Suggest: 30)
5. **Migration Cutover:** Big-bang (all bridges at once) or staggered (one bridge at a time)?
6. **Memory Service Host:** `127.0.0.1:4104` confirmed? Any TLS needed for local?

---

## 9. DECISION LOG (This Analysis)

| Decision | Rationale |
|----------|-----------|
| SQLite WAL + single-writer daemon (D7) | Atomic writes, FTS5, zero-config, matches approved design |
| Dual-mode bridges during migration | Zero-downtime; rollback if service fails |
| Optimistic locking via version column | Simple, works with SQLite; rejects stale writes explicitly |
| Phase 1f deferrable | MVP delivers core value; policy/monitoring are enhancements |
| OpenCode for service, Aider for bridges | Plays to strengths: greenfield vs surgical editing |

---

*End of Gap Analysis. Ready for Hermes review and Stage 1 task decomposition.*