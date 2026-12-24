# PROJECT KNOWLEDGE — Central Knowledge Base

**Project:** PROJECT KNOWLEDGE  
**Priority:** CRITICAL — P0  
**Project owner:** Arthur  
**Project manager:** Hermes  
**Independent audit authority:** DeepSeek Harness  
**Workspace:** `/root/ai-workspace/knowledge-operations/`  
**Scope:** Entire ARTHURCORP environment  
**Status:** Stage 0 — Discovery Complete, Stage 1 — Foundation Complete

---

## Purpose

This is the central organisational knowledge infrastructure for ARTHURCORP. It inventories,
organises, maintains, verifies and distributes useful knowledge across the entire organisation.

## Directory Structure

| Directory | Purpose |
|-----------|---------|
| `README.md` | This file — project overview and navigation |
| `KNOWLEDGE_INDEX.md` | Searchable index of all knowledge |
| `DOCUMENT_REGISTRY.md` | Registry of all discovered documents |
| `ORGANISATION_PROFILE.md` | Organisational identity, structure, principles |
| `KNOWLEDGE_POLICIES.md` | Mandatory knowledge management policies |
| `SYSTEM_ARCHITECTURE.md` | Technical architecture overview |
| `ORGANISATION/` | Organisational identity, structure, procedures |
| `PROJECTS/` | Project-specific knowledge repositories |
| `AGENTS/` | Individual agent knowledge repositories |
| `TECHNICAL_DOCUMENTATION/` | System architecture, deployment, APIs |
| `DECISIONS/` | Architectural decision records |
| `RESEARCH/` | Research findings and investigations |
| `MEMORY/` | Organisation, team, session memory |
| `CHANGELOGS/` | Change history |
| `AUDIT_LOGS/` | Audit trails and verification records |
| `ARCHIVE/` | Superseded and historical documents |
| `TEMPLATES/` | Document templates |
| `SCRIPTS/` | Maintenance and automation scripts |

## Relationship to Existing Systems

This knowledge base is a **coordination layer**, not a replacement for existing systems:

- **Hermes memory** (`/root/.hermes/memories/`) — Hermes native memory, not replaced
- **Team memory** (`/root/ai-workspace/ARTHURCORP_TEAM_MEMORY.md`) — Central organisational facts, indexed here
- **Project memory** (`/root/ai-workspace/PROJECT_MEMORY.md`) — Active project state, indexed here
- **Agent memories** (`/root/ai-workspace/memory/agent-*.md`) — Per-agent memories, indexed here
- **PROJECT LIFELINE** — Recovery infrastructure, documented here
- **PROJECT ZERO** — Memory service project, documented here

## Contributing

All five ARTHURCORP agents (Hermes, OpenCode, Aider, Pi, DeepSeek Harness) contribute
to this knowledge base. Every significant discovery, decision, or change should be
recorded here with verification status and ownership.

## Verification Statuses

- **VERIFIED** — Directly tested or confirmed
- **SOURCE_CONFIRMED** — Supported by an authoritative source
- **REPORTED** — Stated by an agent or user, not independently verified
- **INFERRED** — Reasoned from available evidence
- **UNVERIFIED** — Insufficient evidence
- **SUPERSEDED** — Previously correct but replaced

---

*End of README.md*
