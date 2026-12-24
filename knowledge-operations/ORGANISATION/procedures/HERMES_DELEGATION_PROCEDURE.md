# Hermes Delegation Procedure — ARTHURCORP

Mandatory procedure Hermes (Chief PM & Orchestrator) follows BEFORE delegating
any task to a specialist agent (OpenCode, Aider, Pi, DeepSeek Harness, Cline).

This is the enforcement point for ARTHURCORP Agent Operating Standards.

---

## Step 1 — Confirm the project exists and is scaffolded

Before any work begins, confirm the project has been created via the scaffold:

```
python3 knowledge-operations/SCRIPTS/scaffold_project.py "<Project Name>" <PROJECT_CODE> [owner]
```

If the project folder does not exist under `knowledge-operations/PROJECTS/`, create it first.
Agents must NOT start work on unscaffolded projects.

## Step 2 — Run the enforcement gate

Hermes runs the enforcement gate for the target project and target agent:

```
python3 knowledge-operations/SCRIPTS/enforce_standards.py --project <name> --agent <name>
```

- **Exit 0** = gate passed — proceed to Step 3
- **Exit 1** = gate blocked — Hermes reports violations to Arthur and does NOT delegate
  until violations are resolved

Gate decisions are logged to `knowledge-operations/AUDIT_LOGS/enforcement_gate.log`.

## Step 3 — Load memory layers for the target agent

Before delegating, Hermes ensures the agent receives these memory layers:

1. `ARTHURCORP_TEAM_MEMORY.md` — Central organisational facts
2. `PROJECT_MEMORY.md` — Active project tracking and current objectives (updated first)
3. `memory/agent-<name>.md` — Individual agent identity and context

## Step 4 — Select the appropriate template

Match the work type to a template in `knowledge-operations/TEMPLATES/`:

| Work type | Template |
|-----------|----------|
| New project kickoff | `project_plan_template.md` |
| Architecture decision | `technical_architecture_template.md` |
| Research task | `research_brief_template.md` |
| Architectural / technical decision | `decision_record_template.md` |
| Incident / outage | `incident_report_template.md` |
| Operational procedure | `runbook_template.md` |
| Code change review | `code_review_template.md` |
| Project completion review | `retrospective_template.md` |
| Meeting with Arthur or agents | `meeting_record_template.md` |
| General document | `document_template.md` |
| Agent-to-agent handover | `handover_record_template.md` |

## Step 5 — Delegate to one agent at a time

Per Arthur's directive: **do not spread work across all A2A agents simultaneously.**
Contact one agent at a time to avoid rate limits. Fix bridge errors directly rather
than delegating around them.

## Step 6 — Record the handover

When work passes from Hermes to an agent, or from one agent to another, complete
a Handover Record (`TEMPLATES/handover_record_template.md`) and store it in the
project's `docs/` folder.

## Step 7 — Update PROJECT_MEMORY.md

Immediately after delegation, Hermes updates `PROJECT_MEMORY.md`:
- Project status
- Current task and owner
- Decisions made
- Blockers or risks

## Step 8 — Regenerate the dashboard

After delegation and after work completes, Hermes regenerates the dashboard:

```
python3 knowledge-operations/SCRIPTS/generate_dashboard.py
```

This keeps `PROJECT_DASHBOARD.md` current so all agents see the latest state.

---

## Enforcement Summary

| Gate | Who runs it | When | Blocker? |
|------|-------------|------|----------|
| Scaffold exists | Hermes | Before Step 2 | Yes |
| Enforcement gate | Hermes | Before every delegation | Yes (exit 1 blocks) |
| Memory loaded | Hermes | Before delegation | Yes |
| Template selected | Hermes | Before delegation | Yes |
| One agent at a time | Hermes | Always | Yes |
| Handover recorded | Sending agent | On every handover | Yes |
| PROJECT_MEMORY.md updated | Hermes | After every delegation | Yes |
| Dashboard regenerated | Hermes | After work completes | Yes |

---

*End of Hermes Delegation Procedure*
