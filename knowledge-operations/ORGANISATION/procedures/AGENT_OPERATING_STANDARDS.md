# AGENT OPERATING STANDARDS — ARTHURCORP

Mandatory standards that every ARTHURCORP agent (Hermes, OpenCode, Aider, Pi,
DeepSeek Harness, Cline) must follow on every task. These standards are
enforced by the Resilience Sentinel and audited via `SCRIPTS/agent_standards_check.py`.

---

## 1. Project Creation — Use the Scaffold

Every new ARTHURCORP project MUST be created using:

```
python3 knowledge-operations/SCRIPTS/scaffold_project.py "<Project Name>" <PROJECT_CODE> [owner]
```

- This creates the standard folder structure under `knowledge-operations/PROJECTS/`.
- It generates a `docs/PROJECT_PLAN.md` from the project plan template.
- It creates a `README.md` for the project folder.
- Agents must NOT create ad-hoc project folders outside this scaffold.

**Standard subfolders:**
- `docs/` — Project plan and documentation
- `research/` — Research briefs and technical notes
- `decisions/` — Decision records
- `audit_logs/` — Audit log entries
- `architecture/` — Technical architecture documents
- `code/` — Source code (managed by specialist agents)
- `tests/` — Test suites
- `archive/` — Superseded documents

---

## 2. Knowledge Operations — Load & Use PROJECT_MEMORY.md

Every agent MUST load and reference these memory layers on every task:

1. `ARTHURCORP_TEAM_MEMORY.md` — Central organisational facts
2. `PROJECT_MEMORY.md` — Active project tracking and current objectives
3. `memory/agent-<name>.md` — Individual agent identity and context

Agents must update `PROJECT_MEMORY.md` immediately when:
- A project status changes
- A task is completed or blocked
- A new objective is added
- A decision is made

---

## 3. Document Standards — Use Templates

All new documents MUST use the appropriate template from
`knowledge-operations/TEMPLATES/`:

| Document type | Template file |
|---------------|---------------|
| Project plan | `project_plan_template.md` |
| Technical architecture | `technical_architecture_template.md` |
| Research brief | `research_brief_template.md` |
| Decision record | `decision_record_template.md` |
| Audit log | `audit_log_template.md` |
| General document | `document_template.md` |
| Meeting record | `meeting_record_template.md` |
| Incident report / post-mortem | `incident_report_template.md` |
| Runbook / operations | `runbook_template.md` |
| Code review | `code_review_template.md` |
| Project retrospective | `retrospective_template.md` |

---

## 4. Task Delegation — One Agent at a Time

Per Arthur's directive: **do not spread work across all A2A agents simultaneously.**
- Contact one agent at a time to avoid rate limits.
- Fix bridge errors directly rather than delegating around them.
- All six agents are used, but one at a time.

---

## 5. Knowledge Capture — Record Everything

Per `KNOWLEDGE_POLICIES.md`, agents must capture knowledge when they:
- Discover a new technical fact
- Complete an installation
- Resolve an error
- Identify a failed approach
- Change a configuration
- Make an architectural decision
- Complete a project milestone
- Modify an important document
- Hand work to another agent

Each captured item must include: what happened, what was discovered, why it matters,
which project/agents are affected, relevant files and paths, commands, verification
status, evidence, date/time, and follow-up actions.

---

## 6. Dashboard — Keep It Current

After completing significant work, agents must regenerate the knowledge dashboard:

```
python3 knowledge-operations/SCRIPTS/generate_dashboard.py
```

This keeps `PROJECT_DASHBOARD.md` current and reflects all templates, scripts, and
project folders.

---

## 7. Backup & Failover — Resilience Sentinel

The Resilience Sentinel (`SCRIPTS/resilience_sentinel.py`) monitors all agent
endpoints. If an agent fails:

1. The sentinel logs an incident to `knowledge-operations/AUDIT_LOGS/`.
2. The agent is marked UNAVAILABLE.
3. Tasks are reassigned to the agent's designated backup.
4. Arthur is escalated via `PROJECT_MEMORY.md` outstanding tasks.

Agents must not disable or bypass the sentinel.

---

## 8. Compliance Check & Enforcement

Run the standards checker to verify compliance:

```
python3 knowledge-operations/SCRIPTS/agent_standards_check.py
```

### Enforcement Gate (mandatory before any agent work)

Hermes runs the pre-delegate check BEFORE delegating to any specialist agent:

```
python3 knowledge-operations/SCRIPTS/pre_delegate_check.py <project_name> <agent_name>
```

This single command runs the full pre-delegation sequence (scaffold validation +
standards enforcement + audit logging). It is the mandatory entry point Hermes uses
before assigning any task.

- Exit code `0` = gate passed — agent may proceed
- Exit code `1` = gate **blocked** — agent must NOT proceed until violations are fixed

Hermes follows the mandatory `HERMES_DELEGATION_PROCEDURE.md` (8 steps: scaffold,
gate, memory, template, one-agent-at-a-time, handover, PROJECT_MEMORY.md,
dashboard) before every delegation.

The gate checks:
- Project uses the scaffold (standard subfolders + PROJECT_PLAN.md + README.md)
- All required templates exist
- Infrastructure files (scaffold, dashboard generator, PROJECT_MEMORY.md, standards
  doc) exist
- Gate decisions are logged to `knowledge-operations/AUDIT_LOGS/enforcement_gate.log`

If the gate returns 1, Hermes reports the violations to Arthur and does not delegate
until they are resolved.

---

*End of AGENT_OPERATING_STANDARDS.md*
