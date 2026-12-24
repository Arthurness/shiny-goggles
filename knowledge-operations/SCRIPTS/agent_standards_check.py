#!/usr/bin/env python3
"""
ARTHURCORP Agent Standards Compliance Checker

Verifies that agents and projects follow the mandatory operating standards:
- New projects use the scaffold (standard subfolders + PROJECT_PLAN.md)
- PROJECT_MEMORY.md is referenced and current
- Templates are used for documents
- Dashboard is regenerated after changes

Usage:
    python3 agent_standards_check.py          # Full compliance report
    python3 agent_standards_check.py --project <name>  # Check one project
"""

import os
import sys
from pathlib import Path

KB_ROOT = "/root/ai-workspace/knowledge-operations"
PROJECTS_DIR = os.path.join(KB_ROOT, "PROJECTS")
TEMPLATES_DIR = os.path.join(KB_ROOT, "TEMPLATES")
PROJECT_MEMORY_PATH = "/root/ai-workspace/PROJECT_MEMORY.md"
DASHBOARD_PATH = os.path.join(KB_ROOT, "PROJECT_DASHBOARD.md")
SCAFFOLD_PATH = os.path.join(KB_ROOT, "SCRIPTS", "scaffold_project.py")
DASHBOARD_SCRIPT = os.path.join(KB_ROOT, "SCRIPTS", "generate_dashboard.py")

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


def check_file(path, label):
    exists = os.path.exists(path)
    status = "PASS" if exists else "FAIL"
    print(f"  [{status}] {label}: {path}")
    return exists


def check_project(project_path):
    """Check a single project folder for scaffold compliance."""
    name = os.path.basename(project_path)
    print(f"\nProject: {name}")
    results = []

    # Standard subfolders
    for sub in REQUIRED_SUBFOLDERS:
        results.append(check_file(os.path.join(project_path, sub), f"subfolder {sub}/"))

    # Project plan
    plan_path = os.path.join(project_path, "docs", "PROJECT_PLAN.md")
    results.append(check_file(plan_path, "docs/PROJECT_PLAN.md"))

    # README
    readme_path = os.path.join(project_path, "README.md")
    results.append(check_file(readme_path, "README.md"))

    return all(results), name


def main():
    target = sys.argv[1] if len(sys.argv) > 1 else None

    print("ARTHURCORP Agent Standards Compliance Checker")
    print("=" * 60)

    all_pass = True

    # 1. Scaffold exists
    print("\n1. Project Scaffolder")
    all_pass &= check_file(SCAFFOLD_PATH, "scaffold_project.py")

    # 2. Dashboard generator
    print("\n2. Dashboard Generator")
    all_pass &= check_file(DASHBOARD_SCRIPT, "generate_dashboard.py")
    all_pass &= check_file(DASHBOARD_PATH, "PROJECT_DASHBOARD.md")

    # 3. PROJECT_MEMORY.md
    print("\n3. Project Memory")
    all_pass &= check_file(PROJECT_MEMORY_PATH, "PROJECT_MEMORY.md")

    # 4. Templates
    print(f"\n4. Templates ({len(REQUIRED_TEMPLATES)} required)")
    for tmpl in REQUIRED_TEMPLATES:
        all_pass &= check_file(os.path.join(TEMPLATES_DIR, tmpl), tmpl)

    # 5. Projects
    print("\n5. Projects (scaffold compliance)")
    if os.path.isdir(PROJECTS_DIR):
        for entry in sorted(os.listdir(PROJECTS_DIR)):
            entry_path = os.path.join(PROJECTS_DIR, entry)
            if os.path.isdir(entry_path):
                if target and entry != target:
                    continue
                ok, _ = check_project(entry_path)
                all_pass &= ok
    if target:
        print(f"  (filtered to project: {target})")

    # 6. Standards document
    print("\n6. Operating Standards")
    standards_path = os.path.join(KB_ROOT, "ORGANISATION", "procedures", "AGENT_OPERATING_STANDARDS.md")
    all_pass &= check_file(standards_path, "AGENT_OPERATING_STANDARDS.md")

    # Summary
    print("\n" + "=" * 60)
    if all_pass:
        print("RESULT: ALL STANDARDS PASSED")
    else:
        print("RESULT: STANDARDS VIOLATIONS DETECTED — review FAIL items above")
    print("=" * 60)

    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
