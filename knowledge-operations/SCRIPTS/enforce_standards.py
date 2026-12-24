#!/usr/bin/env python3
"""
ARTHURCORP Standards Enforcement Gate

This is the ENFORCEMENT mechanism for ARTHURCORP agent operating standards.
It is designed to be run as a gate BEFORE any agent begins work on a task.

Usage:
    python3 enforce_standards.py                          # Full compliance gate (all projects)
    python3 enforce_standards.py --project <name>         # Gate on one project only
    python3 enforce_standards.py --project <name> --agent <name>  # Gate for a specific agent+task

Exit codes:
    0 = All standards passed — agent may proceed
    1 = Standards violations detected — agent must NOT proceed until fixed

Hermes runs this before delegating to any specialist agent. If it returns 1,
Hermes blocks the delegation and reports the violations to Arthur.
"""

import os
import sys
import json
from datetime import datetime

KB_ROOT = "/root/ai-workspace/knowledge-operations"
PROJECTS_DIR = os.path.join(KB_ROOT, "PROJECTS")
TEMPLATES_DIR = os.path.join(KB_ROOT, "TEMPLATES")
PROJECT_MEMORY_PATH = "/root/ai-workspace/PROJECT_MEMORY.md"
DASHBOARD_PATH = os.path.join(KB_ROOT, "PROJECT_DASHBOARD.md")
SCAFFOLD_PATH = os.path.join(KB_ROOT, "SCRIPTS", "scaffold_project.py")
DASHBOARD_SCRIPT = os.path.join(KB_ROOT, "SCRIPTS", "generate_dashboard.py")
STANDARDS_PATH = os.path.join(KB_ROOT, "ORGANISATION", "procedures", "AGENT_OPERATING_STANDARDS.md")
GATE_LOG = os.path.join(KB_ROOT, "AUDIT_LOGS", "enforcement_gate.log")

REQUIRED_SUBFOLDERS = ["docs", "research", "decisions", "audit_logs", "architecture", "code", "tests", "archive"]
REQUIRED_TEMPLATES = [
    "project_plan_template.md",
    "technical_architecture_template.md",
    "research_brief_template.md",
    "decision_record_template.md",
    "audit_log_template.md",
    "document_template.md",
    "meeting_record_template.md",
    "incident_report_template.md",
    "runbook_template.md",
    "code_review_template.md",
    "retrospective_template.md",
    "handover_record_template.md",
]


def log_gate_event(project, agent, passed, violations):
    """Log gate decisions to the audit trail for traceability."""
    os.makedirs(os.path.dirname(GATE_LOG), exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    entry = {
        "timestamp": timestamp,
        "project": project,
        "agent": agent,
        "passed": passed,
        "violations": violations,
    }
    with open(GATE_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


def check_file_exists(path, label, violations):
    if not os.path.exists(path):
        violations.append(f"MISSING: {label} — {path}")
        return False
    return True


def check_project_scaffold(project_path, violations):
    """Check a project folder for full scaffold compliance. Returns list of violations."""
    name = os.path.basename(project_path)
    project_violations = []

    # Standard subfolders
    for sub in REQUIRED_SUBFOLDERS:
        if not os.path.isdir(os.path.join(project_path, sub)):
            project_violations.append(f"  [{name}] Missing subfolder: {sub}/")

    # Project plan
    plan_path = os.path.join(project_path, "docs", "PROJECT_PLAN.md")
    if not os.path.exists(plan_path):
        project_violations.append(f"  [{name}] Missing: docs/PROJECT_PLAN.md")

    # README
    readme_path = os.path.join(project_path, "README.md")
    if not os.path.exists(readme_path):
        project_violations.append(f"  [{name}] Missing: README.md")

    violations.extend(project_violations)
    return len(project_violations) == 0


def run_gate(target_project=None, target_agent=None):
    """Run the enforcement gate. Returns True if all standards pass."""
    violations = []

    print("ARTHURCORP Standards Enforcement Gate")
    print("=" * 60)
    if target_agent:
        print(f"Agent: {target_agent}")
    if target_project:
        print(f"Project: {target_project}")
    print()

    # 1. Infrastructure files must exist
    print("1. Infrastructure")
    check_file_exists(SCAFFOLD_PATH, "scaffold_project.py", violations)
    check_file_exists(DASHBOARD_SCRIPT, "generate_dashboard.py", violations)
    check_file_exists(DASHBOARD_PATH, "PROJECT_DASHBOARD.md", violations)
    check_file_exists(PROJECT_MEMORY_PATH, "PROJECT_MEMORY.md", violations)
    check_file_exists(STANDARDS_PATH, "AGENT_OPERATING_STANDARDS.md", violations)

    # 2. All required templates must exist
    print(f"\n2. Templates ({len(REQUIRED_TEMPLATES)} required)")
    for tmpl in REQUIRED_TEMPLATES:
        check_file_exists(os.path.join(TEMPLATES_DIR, tmpl), tmpl, violations)

    # 3. Project scaffold compliance
    print(f"\n3. Project Scaffold Compliance")
    if os.path.isdir(PROJECTS_DIR):
        for entry in sorted(os.listdir(PROJECTS_DIR)):
            entry_path = os.path.join(PROJECTS_DIR, entry)
            if os.path.isdir(entry_path):
                if target_project and entry != target_project:
                    continue
                check_project_scaffold(entry_path, violations)
        if target_project:
            print(f"  (filtered to project: {target_project})")

    # Summary
    print("\n" + "=" * 60)
    if not violations:
        print("RESULT: GATE PASSED — Agent may proceed.")
        log_gate_event(target_project or "ALL", target_agent or "UNSPECIFIED", True, [])
        return True
    else:
        print(f"RESULT: GATE BLOCKED — {len(violations)} violation(s) detected.")
        print()
        print("VIOLATIONS:")
        for v in violations:
            print(f"  - {v}")
        print()
        print("Agent must NOT proceed until violations are resolved.")
        log_gate_event(target_project or "ALL", target_agent or "UNSPECIFIED", False, violations)
        return False


def main():
    target_project = None
    target_agent = None

    args = sys.argv[1:]
    i = 0
    while i < len(args):
        if args[i] == "--project" and i + 1 < len(args):
            target_project = args[i + 1]
            i += 2
        elif args[i] == "--agent" and i + 1 < len(args):
            target_agent = args[i + 1]
            i += 2
        else:
            print(f"Unknown argument: {args[i]}")
            print("Usage: enforce_standards.py [--project <name>] [--agent <name>]")
            sys.exit(2)

    passed = run_gate(target_project, target_agent)
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
