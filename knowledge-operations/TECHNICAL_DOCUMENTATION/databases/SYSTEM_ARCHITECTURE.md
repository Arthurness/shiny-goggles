# SYSTEM ARCHITECTURE — ARTHURCORP Knowledge Infrastructure

## Overview

PROJECT KNOWLEDGE establishes a central organisational knowledge base that coordinates,
indexes, and maintains knowledge across the entire ARTHURCORP environment. It is a
coordination layer — not a replacement for existing agent-native memory systems.

## Four-Layer Memory Architecture

```
Layer 1 — Organisation Memory
  └── ARTHURCORP_TEAM_MEMORY.md (central organisational facts)
  └── Hermes MEMORY.md / USER.md / SOUL.md (native Hermes memory)
  └── ORGANISATION_PROFILE.md (this knowledge base)

Layer 2 — Project Memory
  └── PROJECT_MEMORY.md (active project state)
  └── Per-project directories (project-lifeline/, knowledge-operations/)
  └── Per-project baseline reports and documentation

Layer 3 — Agent Memory
  └── memory/agent-hermes.md, agent-opencode.md, agent-aider.md, agent-pi.md, agent-deepseek-harness.md
  └── Per-agent configuration directories

Layer 4 — Session and Task Memory
  └── Per-A2A context_id session memory
  └── Task checkpoints and recovery state (LIFELINE supervisor database)
```

## Knowledge Flow

```
Agent discovers fact
        │
        ▼
Capture to Layer 4 (session/task memory)
        │
        ▼
Promote to Layer 3 (agent memory) — agent writes to memory/agent-<name>.md
        │
        ▼
Promote to Layer 2 (project memory) — project files updated
        │
        ▼
Promote to Layer 1 (organisation memory) — ARTHURCORP_TEAM_MEMORY.md updated
        │
        ▼
Index in knowledge-operations/ — DOCUMENT_REGISTRY.md, KNOWLEDGE_INDEX.md updated
        │
        ▼
Available to all agents via startup loading and search
```

## System Components

### Knowledge Base (knowledge-operations/)

| Component | Path | Purpose |
|-----------|------|---------|
| README | `README.md` | Project overview and navigation |
| Baseline | `BASELINE_REPORT.md` | Stage 0 discovery results |
| Profile | `ORGANISATION_PROFILE.md` | Organisational identity and structure |
| Policies | `KNOWLEDGE_POLICIES.md` | Mandatory knowledge policies |
| Registry | `DOCUMENT_REGISTRY.md` | Document inventory and status |
| Index | `KNOWLEDGE_INDEX.md` | Searchable index by topic/project/agent/component |
| Architecture | `SYSTEM_ARCHITECTURE.md` | This document — system design |
| Templates | `TEMPLATES/` | Document templates |
| Scripts | `SCRIPTS/` | Maintenance and automation scripts |

### Existing Systems (integrated, not replaced)

| System | Path | Role |
|--------|------|------|
| Hermes memory | `/root/.hermes/memories/` | Native Hermes memory (MEMORY.md, USER.md, SOUL.md) |
| Team memory | `/root/ai-workspace/ARTHURCORP_TEAM_MEMORY.md` | Central organisational facts |
| Project memory | `/root/ai-workspace/PROJECT_MEMORY.md` | Active project state |
| Agent memories | `/root/ai-workspace/memory/agent-*.md` | Per-agent individual memory |
| LIFELINE supervisor | `/root/ai-workspace/project-lifeline/supervisor.py` | Recovery system with task persistence |
| Control Centre | `/root/ai-workspace/health-monitor/` | Dashboard on port 4110 |
| A2A bridges | ports 4100-4103 | Agent communication |

## Knowledge Flow at Agent Startup

Each agent loads relevant knowledge before beginning work:

1. **Hermes** loads: ORGANISATION_PROFILE.md, TEAM_MEMORY.md, active PROJECT_MEMORY.md, relevant technical procedures
2. **OpenCode** loads: Project architecture, development conventions, technical implementation history, outstanding engineering tasks
3. **Aider** loads: Project documentation, coding conventions, known bugs and fixes, previous implementation decisions
4. **Pi** loads: Organisational context, assigned project knowledge, relevant research and verification history
5. **DeepSeek Harness** loads: Project history, architecture and technical records, previous audit findings

Loading is relevance-based — not the entire knowledge base is loaded into every context window. Compact summaries and links to authoritative documents are provided.

## Integration Points

### LIFELINE Integration
- Recovery architecture documented in knowledge base
- Provider and bridge findings documented
- Incidents and recovery procedures recorded
- Task recovery knowledge preserved

### Control Centre Integration
- LIFELINE dashboard accessible at port 4110
- API proxy endpoints: `/api/lifeline/status`, `/api/lifeline/dashboard`, `/api/lifeline/fallback/report`, `/api/lifeline/incidents`

### A2A Bridge Integration
- Bridges load team memory + individual memory at request time (not cached)
- Bridges return structured errors (not HTTP 500) when inference unavailable
- Bridge health monitored by LIFELINE supervisor

## Maintenance Architecture

### Automated Maintenance (planned Stage 5)

Scripts in `SCRIPTS/` will provide:
- Document discovery and registry updates
- Missing-file detection
- Broken reference detection
- Duplicate detection
- Document metadata extraction
- Change detection
- Knowledge indexing
- Archive management
- Audit reporting
- Backup creation

### Verification Architecture

| Verifier | Responsibility |
|----------|---------------|
| DeepSeek Harness | Independent architecture audit, identify contradictions |
| Pi | Independent verification of technical and operational claims |
| Aider | Data integrity and safe update testing |
| OpenCode | Indexing, automation, and retrieval testing |
| Hermes | Organisational integration and agent adoption verification |

---

*End of SYSTEM_ARCHITECTURE.md*
