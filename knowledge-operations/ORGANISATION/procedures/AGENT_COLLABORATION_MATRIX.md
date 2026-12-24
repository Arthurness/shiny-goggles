# Agent Collaboration Matrix — ARTHURCORP

Defines which agents collaborate on which types of work, and the handover flow
between them. This ensures agents work TOGETHER rather than in silos.

---

## Agent Roles & Primary Responsibilities

| Agent | Role | Endpoint | Primary Focus |
|-------|------|----------|---------------|
| Hermes | Chief PM & Orchestrator | Native | Planning, delegation, coordination, QC, enforcement |
| OpenCode | Primary Software Developer | http://127.0.0.1:4100 | Greenfield features, heavy implementation |
| Aider | Code Editing & Git | http://127.0.0.1:4101 | Surgical edits, refactoring, transaction safety |
| Pi | Lightweight Coding & Technical | http://127.0.0.1:4102 | Recon, verification, scripts, docs |
| DeepSeek Harness | Reasoning & Specialist Dev | http://127.0.0.1:4103 | Architecture, security, extended reasoning |
| Cline | Software Development | http://127.0.0.1:4106 | Software development, debugging |

---

## Collaboration Rules

**C1 — One agent at a time.** Per Arthur's directive: do not spread work across all
A2A agents simultaneously. Contact one agent at a time to avoid rate limits.

**C2 — Fix bridge errors directly.** Do not delegate around a broken bridge — fix it.

**C3 — Mandatory handover.** When work passes from one agent to another, a
Handover Record (TEMPLATES/handover_record_template.md) must be completed and
stored in the project's `docs/` folder.

**C4 — Hermes coordinates all handoffs.** Hermes is notified of every agent-to-agent
handover and updates PROJECT_MEMORY.md accordingly.

**C5 — Shared project folder.** All agents working on the same project use the same
scaffolded folder under `knowledge-operations/PROJECTS/`. No agent creates
ad-hoc project folders outside the scaffold.

**C6 — Dashboard updated after collaboration.** After any multi-agent work, the
knowledge dashboard is regenerated so all agents see the current state.

---

## Recommended Collaboration Flows

### Flow A: Feature Implementation (OpenCode → Aider → Pi)
1. **OpenCode** implements the feature in `code/`
2. **Hermes** creates handover record → **Aider** reviews/refactors
3. **Hermes** creates handover record → **Pi** verifies & tests
4. All three update `docs/`, `tests/`, and `audit_logs/`

### Flow B: Architecture Decision (DeepSeek → Hermes → OpenCode)
1. **DeepSeek Harness** produces architecture review
2. **Hermes** records decision in `decisions/` and PROJECT_MEMORY.md
3. **OpenCode** implements per the approved architecture

### Flow C: Incident Response (Any agent → Hermes → All)
1. Any agent detects an issue → logs to `audit_logs/`
2. **Hermes** assesses severity, assigns owner
3. Owner agent fixes; all agents notified via PROJECT_MEMORY.md

### Flow D: Project Kickoff (Hermes → Scaffold → Assigned Agent)
1. **Hermes** runs `scaffold_project.py` to create project folder
2. **Hermes** assigns primary agent based on role fit
3. Agent fills in `docs/PROJECT_PLAN.md`
4. Agent begins work per Flow A/B/C as appropriate

---

## Handover Tracking

All handovers are recorded in `knowledge-operations/AUDIT_LOGS/` via the
Resilience Sentinel and the Handover Record template. Hermes reviews the
handover log during each coordination cycle.

---

## Enforcement

The Resilience Sentinel (`SCRIPTS/resilience_sentinel.py`) monitors agent health.
The Standards Enforcement Gate (`SCRIPTS/enforce_standards.py`) blocks agents
from starting work on non-compliant projects.

Agents who bypass these rules are reported to Arthur via PROJECT_MEMORY.md
outstanding tasks.

---
*End of Agent Collaboration Matrix*
