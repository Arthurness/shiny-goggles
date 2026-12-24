#!/usr/bin/env python3
"""
ARTHURCORP Pre-Delegate Check — single entry point for Hermes before delegating.

Runs the full pre-delegation sequence in one command:

    python3 pre_delegate_check.py <project_name> <agent_name>

Exit codes:
    0 = Safe to delegate
    1 = Blocked — violations must be resolved first

This is the mandatory gate Hermes invokes before assigning any task to a
specialist agent. It combines scaffold validation, standards enforcement, and
audit logging.
"""

import os
import sys
import subprocess

KB_ROOT = "/root/ai-workspace/knowledge-operations"
SCRIPTS_DIR = os.path.join(KB_ROOT, "SCRIPTS")
ENFORCE_SCRIPT = os.path.join(SCRIPTS_DIR, "enforce_standards.py")


def main():
    if len(sys.argv) != 3:
        print("Usage: python3 pre_delegate_check.py <project_name> <agent_name>")
        print("Example: python3 pre_delegate_check.py Project_Lifeline OpenCode")
        sys.exit(2)

    project = sys.argv[1]
    agent = sys.argv[2]

    print("ARTHURCORP Pre-Delegate Check")
    print("=" * 50)
    print(f"Project: {project}")
    print(f"Agent:   {agent}")
    print()

    # Run the enforcement gate
    result = subprocess.run(
        [sys.executable, ENFORCE_SCRIPT, "--project", project, "--agent", agent],
    )

    print()
    print("=" * 50)
    if result.returncode == 0:
        print("PRE-DELEGATE CHECK: PASSED — Safe to delegate.")
        return 0
    else:
        print("PRE-DELEGATE CHECK: BLOCKED — Do not delegate.")
        print("Resolve the violations above, then re-run this check.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
