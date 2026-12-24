#!/usr/bin/env python3
"""
ARTHURCORP Knowledge Operations - Project Scaffolder
Creates a new project folder structure from templates under knowledge-operations/PROJECTS/.

Usage:
    python3 scaffold_project.py "Project Name" PROJ-001
    python3 scaffold_project.py "Project Dusklight" PROJ-002 --owner Arthur
"""

import os
import sys
import shutil
from datetime import datetime

KB_ROOT = "/root/ai-workspace/knowledge-operations"
PROJECTS_DIR = os.path.join(KB_ROOT, "PROJECTS")
TEMPLATES_DIR = os.path.join(KB_ROOT, "TEMPLATES")


def scaffold(project_name, project_code, owner="Arthur"):
    if not project_name or not project_code:
        print("Usage: scaffold_project.py <Project Name> <PROJECT_CODE> [owner]")
        sys.exit(1)

    # Sanitise folder name
    folder_name = project_name.strip().replace(" ", "_")
    project_path = os.path.join(PROJECTS_DIR, folder_name)

    if os.path.exists(project_path):
        print(f"Error: project folder already exists: {project_path}")
        sys.exit(1)

    # Standard subfolders
    subfolders = [
        "docs",
        "research",
        "decisions",
        "audit_logs",
        "architecture",
        "code",
        "tests",
        "archive",
    ]

    # Create project folder structure
    os.makedirs(project_path, exist_ok=True)
    for sub in subfolders:
        os.makedirs(os.path.join(project_path, sub), exist_ok=True)

    # Generate project plan from template
    template_path = os.path.join(TEMPLATES_DIR, "project_plan_template.md")
    with open(template_path, "r", encoding="utf-8") as f:
        plan = f.read()

    today = datetime.now().strftime("%Y-%m-%d")
    plan = plan.replace("- **Project Name**: \n", f"- **Project Name**: {project_name}\n")
    plan = plan.replace("- **Project Code**: \n", f"- **Project Code**: {project_code}\n")
    plan = plan.replace("- **Owner / Author**: Arthur / Hermes\n", f"- **Owner / Author**: {owner} / Hermes\n")
    plan = plan.replace("- **Start Date**: YYYY-MM-DD\n", f"- **Start Date**: {today}\n")
    plan = plan.replace("- **YYYY-MM-DD**: Project initiated.\n", f"- **{today}**: Project initiated.\n")

    plan_path = os.path.join(project_path, "docs", "PROJECT_PLAN.md")
    with open(plan_path, "w", encoding="utf-8") as f:
        f.write(plan)

    # Create a README for the project folder
    readme = f"""# {project_name} ({project_code})

ARTHURCORP project scaffolded on {today}.

## Structure
- `docs/` — Project plan and documentation
- `research/` — Research briefs and technical notes
- `decisions/` — Decision records
- `audit_logs/` — Audit log entries
- `architecture/` — Technical architecture documents
- `code/` — Source code (managed by specialist agents)
- `tests/` — Test suites
- `archive/` — Superseded documents

## Knowledge Base
- Project plan: `docs/PROJECT_PLAN.md`
- Dashboard: `{KB_ROOT}/PROJECT_DASHBOARD.md`

## Status
Planning — see `docs/PROJECT_PLAN.md` for full details.
"""
    readme_path = os.path.join(project_path, "README.md")
    with open(readme_path, "w", encoding="utf-8") as f:
        f.write(readme)

    print(f"Project '{project_name}' ({project_code}) scaffolded at:")
    print(f"  {project_path}")
    print(f"  Project plan: {plan_path}")
    print(f"  Readme: {readme_path}")
    print("")
    print("Next steps:")
    print("  1. Edit docs/PROJECT_PLAN.md to fill in objectives and scope.")
    print("  2. Delegate work to specialist agents one at a time (avoid rate limits).")
    print("  3. Regenerate the dashboard: python3 SCRIPTS/generate_dashboard.py")


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else ""
    code = sys.argv[2] if len(sys.argv) > 2 else ""
    owner = sys.argv[3] if len(sys.argv) > 3 else "Arthur"
    scaffold(name, code, owner)
