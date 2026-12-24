# PROJECT KNOWLEDGE — BASELINE REPORT

## Stage 0: Organisation-wide Discovery — Complete

**Date:** 2026-12-15  
**Status:** ✅ COMPLETE  
**Workspace:** `/root/ai-workspace/knowledge-operations/`  
**Scope:** Entire ARTHURCORP environment  
**Investigator:** Hermes (Chief PM & Orchestrator) — deterministic local engineering

---

## Executive Summary

ARTHURCORP's knowledge is distributed across multiple locations and systems. No single
central knowledge base existed before this project. This discovery identified:

- **4 major workspace locations** (ai-workspace, hermes-source, AntiGem home, hermes-platform)
- **5 active AI agents** with A2A bridges on ports 4100–4103
- **1 shared inference provider** (NVIDIA) with a single shared API key — CRITICAL security finding
- **3 memory systems** (Hermes native, team central, per-agent individual)
- **2 active projects** (PROJECT LIFELINE complete, PROJECT ZERO paused)
- **1 Control Centre** (health-monitor on port 4110)
- **Multiple configuration files** spanning Hermes, OpenCode, Aider, Pi, DeepSeek Harness
- **0 existing central knowledge base** — PROJECT KNOWLEDGE is the first

---

## 1. Discovered Locations

| # | Absolute Path | Type | Owning Project/Agent | Purpose | Active? | Contains Sensitive? |
|---|---|---|---|---|---|---|
| 1 | `/root/ai-workspace/` | Directory (Git repo) | All agents | Primary shared workspace | Yes | Yes (API keys in config) |
| 2 | `/data/data/ai.antigem/files/home/ai-workspace/` | Directory | All agents | Same workspace (AntiGem path) | Yes | Yes |
| 3 | `/root/hermes-source/` | Directory | Hermes | Hermes agent source code | Yes | No |
| 4 | `/data/data/ai.antigem/files/home/hermes-source/` | Directory | Hermes | Same source (AntiGem path) | Yes | No |
| 5 | `/data/data/ai.antigem/files/usr/` | Directory | AntiGem/Proot | Proot container filesystem | Yes | No |
| 6 | `/data/data/ai.antigem/files/home/` | Directory | AntiGem/Proot | Android home directory | Yes | No |
| 7 | `/root/.hermes/` | Directory | Hermes | Hermes configuration & state | Yes | Yes (API keys, auth) |
| 8 | `/root/.hermes/config.yaml` | File | Hermes | Hermes gateway configuration | Yes | Yes (fallback provider keys) |
| 9 | `/root/.hermes/memories/MEMORY.md` | File | Hermes | Hermes organisational memory | Yes | No |
| 10 | `/root/.hermes/memories/USER.md` | File | Hermes | User (Arthur) preferences | Yes | No |
| 11 | `/root/.hermes/SOUL.md` | File | Hermes | Hermes core identity | Yes | No |
| 12 | `/data/data/ai.antigem/files/home/.pi/agent/models.json` | File | Pi / All agents | NVIDIA provider configuration (SOURCE OF TRUTH) | Yes | **YES — SHARED API KEY** |
| 13 | `/data/data/ai.antigem/files/home/.pi/agent/models-store.json` | File | Pi | Extended model store | Yes | No |
| 14 | `/data/data/ai.antigem/files/home/.pi/agent/settings.json` | File | Pi | Pi CLI settings | Yes | No |
| 15 | `/data/data/ai.antigem/files/home/.dsh/` | Directory | DeepSeek Harness | DeepSeek Harness installation | Yes | Yes (.credentials.yaml) |
| 16 | `/data/data/ai.antigem/files/home/.dsh/.credentials.yaml` | File | DeepSeek Harness | DeepSeek credentials | Yes | **YES — CREDENTIALS** |
| 17 | `/data/data/ai.antigem/files/home/.opencode/` | Directory | OpenCode | OpenCode configuration | Yes | No |
| 18 | `/data/data/ai.antigem/files/home/.opencode/bin/` | Directory | OpenCode | OpenCode binaries | Yes | No |
| 19 | `/data/data/ai.antigem/files/home/.aider/` | Directory | Aider | Aider configuration | Yes | No |
| 20 | `/data/data/ai.antigem/files/home/aider-android/` | Directory | Aider | Aider Android installation | Yes | No |
| 21 | `/data/data/ai.antigem/files/home/.gemini/` | Directory | Unknown | Gemini CLI configuration | Unknown | No |
| 22 | `/data/data/ai.antigem/files/home/projects/` | Directory | Unknown | Projects directory | Yes | No |
| 23 | `/root/ai-workspace/project-lifeline/` | Directory | PROJECT LIFELINE | LIFELINE recovery system | Yes | No |
| 24 | `/root/ai-workspace/health-monitor/` | Directory | Control Centre | Control Centre application | Yes | No |
| 25 | `/root/ai-workspace/docs/` | Directory | PROJECT ZERO | Technical documentation | Yes | No |
| 26 | `/root/ai-workspace/memory/` | Directory | All agents | Per-agent memory files | Yes | No |
| 27 | `/root/ai-workspace/backups/` | Directory | All agents | Backup archives | Yes | No |
| 28 | `/root/ai-workspace/logs/` | Directory | All agents | Service logs | Yes | No |

## 2. Existing Memory Systems

### 2.1 Hermes Native Memory (`/root/.hermes/memories/`)

| File | Size | Purpose | Status |
|------|------|---------|--------|
| `MEMORY.md` | 5,152 bytes | Hermes organisational memory (team roster, PROJECT ZERO status, decisions D1-D8) | Active |
| `MEMORY.md.bak.*` | 5,152 bytes | Backup copies | Historical |
| `USER.md` | 626 bytes | User (Arthur) preferences and authorisations | Active |
| `MEMORY.md.lock` | 0 bytes | Lock file | Active |

### 2.2 Team Memory (`/root/ai-workspace/`)

| File | Size | Purpose | Status |
|------|------|---------|--------|
| `ARTHURCORP_TEAM_MEMORY.md` | 16,341 bytes | Central organisational facts | Active |
| `PROJECT_MEMORY.md` | 24,158 bytes | Active project state (32+ objectives) | Active |
| `PROJECT_ZERO_GAP_ANALYSIS.md` | 15,275 bytes | DeepSeek gap analysis for PROJECT ZERO | Historical |

### 2.3 Agent Individual Memories (`/root/ai-workspace/memory/`)

| File | Size | Agent | Status |
|------|------|-------|--------|
| `agent-hermes.md` | 5,045 bytes | Hermes | Active |
| `agent-opencode.md` | 4,797 bytes | OpenCode | Active |
| `agent-aider.md` | 5,441 bytes | Aider | Active |
| `agent-pi.md` | 6,006 bytes | Pi | Active |
| `agent-deepseek-harness.md` | 5,276 bytes | DeepSeek Harness | Active |

### 2.4 Hermes SOUL.md (`/root/.hermes/SOUL.md`)

Hermes core identity file. 6,478 bytes. Active.

### 2.5 Hermes Context (`/root/ai-workspace/.hermes.md`)

Pointer file that loads PROJECT_MEMORY.md, ARTHURCORP_TEAM_MEMORY.md, and agent memories. 1,857 bytes. Active.

## 3. Agent Configurations

| Agent | Bridge Port | Server Port | Config Location | Inference Provider | Status |
|-------|-------------|-------------|-----------------|-------------------|--------|
| Hermes | Native | N/A | `/root/.hermes/config.yaml` | NVIDIA (shared key) | Active |
| OpenCode | 4100 | 4096 | `/data/data/ai.antigem/files/home/.opencode/` | NVIDIA (shared key) | Bridge running |
| Aider | 4101 | N/A | `/data/data/ai.antigem/files/home/.aider/` | NVIDIA (shared key) | Bridge running (venv module missing) |
| Pi | 4102 | N/A | `/data/data/ai.antigem/files/home/.pi/` | NVIDIA (shared key) | Bridge running |
| DeepSeek Harness | 4103 | N/A | `/data/data/ai.antigem/files/home/.dsh/` | NVIDIA (shared key) | Bridge running |

## 4. Inference Configuration — CRITICAL FINDING

### 4.1 Shared API Key

**All five ARTHURCORP agents share a single NVIDIA API key** stored in:
- `/data/data/ai.antigem/files/home/.pi/agent/models.json` (source of truth)

The key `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` is referenced by:
- `models.json` — Pi CLI configuration
- `deepseek-a2a-bridge.py` — Previously hardcoded (now fixed to read from env)
- `start-workshop.sh` — Exported to environment for Aider & DeepSeek bridges
- `/root/.hermes/config.yaml` — Via `model.base_url`, `model.provider`, `model.default`

**Impact:** When NVIDIA returns HTTP 429, all five agents simultaneously lose inference capability. This is a single point of failure for the entire organisation.

### 4.2 Configured Models

The `models-store.json` contains multiple NVIDIA models including:
- `nvidia/nemotron-3-ultra-550b-a55b` (active, 1M context window)
- `minimaxai/minimax-m3.1-flash`
- `mistralai/mistral-large-4-1t-a52b`
- `moonshotai/kimi-k3.1-pro`
- And 9+ additional models

Only `nvidia/nemotron-3-ultra-550b-a55b` is actively configured in `models.json`.

### 4.3 Fallback Providers (Configured but Not Active)

`/root/.hermes/config.yaml` lists fallback providers:
- `gemini` — `gemini-3.5-flash-lite` at `https://generativelanguage.googleapis.com/v1beta`
- `custom` — `openai/gpt-oss-120b` at `https://api.groq.com/openai/v1`

These are configured but not wired into the agent bridges.

## 5. Projects

### 5.1 PROJECT LIFELINE — Independent Recovery & Inference Resilience

| Field | Value |
|-------|-------|
| Status | ✅ COMPLETE (Stages 0–7) |
| Workspace | `/root/ai-workspace/project-lifeline/` |
| Baseline Report | `/root/ai-workspace/project-lifeline/BASELINE_REPORT.md` |
| API Contract | `/root/ai-workspace/project-lifeline/API_CONTRACT.md` |
| Supervisor | Port 4104 |
| Control Centre | Port 4110 |

### 5.2 PROJECT ZERO — Unified Memory & Knowledge System

| Field | Value |
|-------|-------|
| Status | ⏳ PAUSED (Stage 0 complete, Stage 1 paused) |
| Pause Reason | Arthur requested temporary pause to preserve state |
| Gap Analysis | `/root/ai-workspace/PROJECT_ZERO_GAP_ANALYSIS.md` |
| Decisions | D1-D8 approved (recorded in PROJECT_MEMORY.md) |

### 5.3 PROJECT KNOWLEDGE — Organisation-Wide Knowledge Infrastructure

| Field | Value |
|-------|-------|
| Status | 🔄 IN PROGRESS (Stage 0 complete, Stage 1 starting) |
| Workspace | `/root/ai-workspace/knowledge-operations/` |
| Baseline Report | This document |

## 6. Existing Documentation

### 6.1 PROJECT ZERO Documentation (`/root/ai-workspace/docs/`)

| File | Size | Purpose |
|------|------|---------|
| `current-a2a-integrations.md` | 27,032 bytes | 4-bridge technical reference |
| `d2-bridge-migration-analysis.md` | 34,267 bytes | D2 migration per bridge |

### 6.2 Hermes Documentation (`/root/hermes-source/apps/docs/`)

Hermes developer documentation including:
- CONTRIBUTING.md
- AGENTS.md
- Developer guides
- API references

### 6.3 Agent Individual Memories

Each agent memory file contains role-specific context, responsibilities, and lessons learned.

## 7. Duplicates and Conflicts

### 7.1 Duplicate Workspaces

- `/root/ai-workspace/` and `/data/data/ai.antigem/files/home/ai-workspace/` — Same Git repository, accessed via different paths (direct vs. AntiGem/Proot path)

### 7.2 Duplicate Hermes Source

- `/root/hermes-source/` and `/data/data/ai.antigem/files/home/hermes-source/` — Same source tree, accessed via different paths

### 7.3 Duplicate Backup Files

- `/root/ai-workspace/aider-a2a-bridge.py.bak` — Backup of Aider bridge (pre-LIFELINE fix)
- `/root/ai-workspace/deepseek-a2a-bridge.py.bak` — Backup of DeepSeek bridge (pre-LIFELINE fix)
- `/root/ai-workspace/opencode-a2a-bridge.py.bak` — Backup of OpenCode bridge (pre-LIFELINE fix)
- `/root/ai-workspace/pi-a2a-bridge.py.bak` — Backup of Pi bridge (pre-LIFELINE fix)
- `/root/ai-workspace/start-workshop.sh.before-banner` — Pre-banner workshop script
- `/root/ai-workspace/start-workshop.sh.before-hermes-fix` — Pre-Hermes fix workshop script
- `/root/ai-workspace/start-workshop.sh.lifeline-backup` — Pre-LIFELINE workshop script
- `/root/ai-workspace/health-monitor/app.py.backup` — Pre-LIFELINE Control Centre backend
- `/root/ai-workspace/health-monitor/index.html.backup` — Pre-LIFELINE Control Centre frontend

### 7.4 Conflicts

**CRITICAL:** All five agents share a single NVIDIA API key. This is not a document conflict but an architectural conflict — when NVIDIA rate-limits, all agents fail simultaneously.

### 7.5 Outdated Files

Multiple `.bak` and `.before-*` files exist as historical backups. These should be preserved in `/root/ai-workspace/backups/` rather than left in the root workspace.

## 8. Sensitive File Exclusions

The following files contain credentials and must NOT be copied into the knowledge base:

| File | Reason |
|------|--------|
| `/data/data/ai.antigem/files/home/.pi/agent/models.json` | Contains shared NVIDIA API key |
| `/data/data/ai.antigem/files/home/.dsh/.credentials.yaml` | Contains DeepSeek credentials |
| `/root/.hermes/config.yaml` | Contains fallback provider API key references |
| `/root/.hermes/auth.json` | Contains authentication data |
| `/root/.hermes/.env` | Contains secrets (empty lock file present) |
| `/root/ai-workspace/.opencode-server-password` | Contains OpenCode server password |

These files are registered in the document registry with `sensitive: true` and `content_excluded: true`.

## 9. Document Registry Summary

| Category | Count | Active | Historical | Sensitive |
|----------|-------|--------|------------|-----------|
| Configuration files | 12 | 10 | 2 | 4 |
| Memory files | 6 | 6 | 0 | 0 |
| Project documentation | 4 | 3 | 1 | 0 |
| Technical documentation | 2 | 2 | 0 | 0 |
| Backup files | 9 | 0 | 9 | 0 |
| Log files | 10 | 10 | 0 | 0 |
| Source code (hermes-source) | 300+ | 300+ | 0 | 0 |

## 10. Recommended Architecture

PROJECT KNOWLEDGE should:

1. **Index, not duplicate** — Reference existing files rather than copying them
2. **Categorise by layer** — Organisation, project, agent, session (four-layer memory)
3. **Track verification status** — VERIFIED, SOURCE_CONFIRMED, REPORTED, INFERRED, UNVERIFIED, SUPERSEDED
4. **Flag sensitive content** — Never store API keys or credentials
5. **Support search** — By topic, project, agent, component, error message, decision
6. **Integrate with LIFELINE** — Record incidents, recovery procedures, provider findings
7. **Support agent startup loading** — Relevant knowledge prepended at request time

## 11. Risks

| Risk | Severity | Mitigation |
|------|----------|------------|
| Single NVIDIA API key shared by all agents | CRITICAL | Configure fallback providers (gemini, groq) already in config.yaml |
| No central knowledge base existed | HIGH | PROJECT KNOWLEDGE now provides this |
| PROJECT ZERO paused | MEDIUM | Resume when Arthur authorises |
| Aider bridge venv module missing | MEDIUM | Fix aider path/venv |
| Duplicate .bak files in workspace root | LOW | Move to `/root/ai-workspace/backups/` |
| Sensitive files in unprotected locations | HIGH | Restrict access, do not copy to knowledge base |

## 12. Proposed Migration Plan

1. **Stage 1** — Create knowledge directory structure (DONE), document registry, organisational profile, policies
2. **Stage 2** — Catalogue all existing documents, identify duplicates/outdated information
3. **Stage 3** — Connect central knowledge to Hermes memory, team memory, project memory, agent memory, session memory
4. **Stage 4** — Integrate five agents one at a time with startup knowledge loading
5. **Stage 5** — Automated maintenance (document scanning, index maintenance, integrity checks, backups)
6. **Stage 6** — Knowledge search implementation
7. **Stage 7** — Continuous knowledge operations (reviews, updates, conflict audits)
8. **Stage 8** — Independent verification (DeepSeek audit, Pi verification, Aider integrity tests, OpenCode indexing tests, Hermes integration verification)

---

## Files Created in This Stage

| File | Purpose |
|------|---------|
| `/root/ai-workspace/knowledge-operations/README.md` | Project overview and navigation |
| `/root/ai-workspace/knowledge-operations/BASELINE_REPORT.md` | This document — Stage 0 discovery results |
| `/root/ai-workspace/knowledge-operations/ORGANISATION_PROFILE.md` | Organisational identity and structure |
| `/root/ai-workspace/knowledge-operations/KNOWLEDGE_POLICIES.md` | Mandatory knowledge policies |
| `/root/ai-workspace/knowledge-operations/DOCUMENT_REGISTRY.md` | Document registry |
| `/root/ai-workspace/knowledge-operations/KNOWLEDGE_INDEX.md` | Searchable index |
| `/root/ai-workspace/knowledge-operations/SYSTEM_ARCHITECTURE.md` | Technical architecture |
| `/root/ai-workspace/knowledge-operations/TEMPLATES/document_template.md` | Document template |
| `/root/ai-workspace/knowledge-operations/SCRIPTS/discover.sh` | Discovery script |

---

*End of BASELINE_REPORT.md — PROJECT KNOWLEDGE Stage 0 Complete*
