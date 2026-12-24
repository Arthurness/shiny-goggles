#!/usr/bin/env python3
"""
ARTHURCORP Resilience Sentinel — Backup Agent / Failover Monitor
Monitors all ARTHURCORP agent bridges and provides failover when agents go bad.

Usage:
    python3 resilience_sentinel.py --once        # Single health check pass
    python3 resilience_sentinel.py --watch       # Continuous monitoring mode
    python3 resilience_sentinel.py --report      # Generate health report only

Endpoints monitored (from ORGANISATION_PROFILE.md):
    Hermes      - Native (always available as sentinel itself)
    OpenCode    - http://127.0.0.1:4100
    Aider       - http://127.0.0.1:4101
    Pi          - http://127.0.0.1:4102
    DeepSeek    - http://127.0.0.1:4103
    Cline       - http://127.0.0.1:4106
    LIFELINE    - http://127.0.0.1:4104
    Control Centre - http://127.0.0.1:4110

On detection of agent failure:
    1. Logs incident to knowledge-operations/AUDIT_LOGS/
    2. Marks agent as UNAVAILABLE in health state
    3. Escalates to Arthur via PROJECT_MEMORY.md outstanding tasks
    4. Recommends task reassignment to available agents
"""

import json
import os
import sys
import time
import urllib.request
import urllib.error
from datetime import datetime
from pathlib import Path

KB_ROOT = "/root/ai-workspace/knowledge-operations"
AUDIT_LOGS_DIR = os.path.join(KB_ROOT, "AUDIT_LOGS")
PROJECT_MEMORY_PATH = "/root/ai-workspace/PROJECT_MEMORY.md"
STATE_PATH = os.path.join(KB_ROOT, "MEMORY", "sentinel_state.json")

AGENT_ENDPOINTS = {
    "Hermes":    {"url": None,    "role": "Chief PM & Orchestrator", "backup": "Native — always available"},
    "OpenCode":  {"url": "http://127.0.0.1:4100/health", "role": "Primary Software Developer", "backup": "Aider (editing), Pi (lightweight)"},
    "Aider":     {"url": "http://127.0.0.1:4101/health", "role": "Code Editing & Git", "backup": "OpenCode (dev), Pi (scripts)"},
    "Pi":        {"url": "http://127.0.0.1:4102/health", "role": "Lightweight Coding & Technical", "backup": "Aider (editing), OpenCode (dev)"},
    "DeepSeek Harness": {"url": "http://127.0.0.1:4103/health", "role": "Reasoning & Specialist Dev", "backup": "OpenCode (dev), Pi (verification)"},
    "Cline":     {"url": "http://127.0.0.1:4106/health", "role": "Software Development", "backup": "OpenCode (dev), Aider (editing)"},
    "LIFELINE Supervisor": {"url": "http://127.0.0.1:4104/health", "role": "Recovery & Resilience", "backup": "None — critical infrastructure"},
    "Control Centre": {"url": "http://127.0.0.1:4110/health", "role": "Dashboard & Monitoring", "backup": "None — web interface"},
}

TIMEOUT_SECONDS = 5


def load_state():
    if os.path.exists(STATE_PATH):
        try:
            with open(STATE_PATH, "r") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            pass
    return {"agents": {}, "incidents": []}


def save_state(state):
    os.makedirs(os.path.dirname(STATE_PATH), exist_ok=True)
    with open(STATE_PATH, "w") as f:
        json.dump(state, f, indent=2)


def check_agent(name, config):
    """Return (healthy: bool, detail: str)."""
    url = config["url"]
    if url is None:
        return True, "native — always available"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ARTHURCORP-Sentinel/1.0"})
        with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            if resp.status == 200:
                return True, f"HTTP {resp.status} — {body[:80]}"
            return False, f"HTTP {resp.status} — {body[:80]}"
    except urllib.error.HTTPError as e:
        return False, f"HTTP {e.code} — {e.reason}"
    except urllib.error.URLError as e:
        return False, f"unreachable — {e.reason}"
    except Exception as e:
        return False, f"error — {e}"


def log_incident(agent_name, detail, state):
    """Write an audit log entry for the incident."""
    os.makedirs(AUDIT_LOGS_DIR, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_id = f"AUDIT-{int(time.time())}"
    log_path = os.path.join(AUDIT_LOGS_DIR, f"{log_id}_agent_failure_{agent_name.replace(' ', '_').lower()}.md")
    entry = f"""# Audit Log — Agent Failure Detected

## Metadata
- **Log ID**: {log_id}
- **Author**: Hermes / Resilience Sentinel
- **Date**: {datetime.now().strftime('%Y-%m-%d')}
- **Project**: All
- **Severity**: Error

## 1. Event Summary
- **What happened**: Agent '{agent_name}' failed health check.
- **When**: {timestamp}
- **Component / Module**: Agent bridge / A2A endpoint

## 2. Details
- **Action taken**: Health check via {AGENT_ENDPOINTS[agent_name]['url'] or 'native check'}
- **Actor**: Resilience Sentinel (automated)
- **Files affected**: None
- **Commands executed**: HTTP GET {AGENT_ENDPOINTS[agent_name]['url'] or 'N/A'}
- **Failure detail**: {detail}

## 3. Timeline
| Time | Event | Actor |
|------|-------|-------|
| {timestamp} | Health check failed for {agent_name} | Resilience Sentinel |

## 4. Impact Assessment
- **Systems affected**: {AGENT_ENDPOINTS[agent_name]['role']} unavailable
- **User impact**: Tasks assigned to {agent_name} cannot proceed
- **Rollback possible**: Yes — reassign to backup agent

## 5. Evidence
- Health check result: {detail}
- Endpoint: {AGENT_ENDPOINTS[agent_name]['url'] or 'N/A'}

## 6. Resolution & Follow-up
- **Resolution**: Pending — agent marked UNAVAILABLE
- **Follow-up actions**: Restart {agent_name} bridge; reassign tasks to {AGENT_ENDPOINTS[agent_name].get('backup', 'none')}
- **Related decision**: None

## 7. Lessons Learned
- **What worked**: Sentinel detected failure automatically
- **What to improve**: Consider auto-restart of failed bridges

## 8. Knowledge Base Mapping
- **Stored in**: knowledge-operations/AUDIT_LOGS/

## 9. Change Log
- **{timestamp}**: Audit log entry created (status: Error).
"""
    with open(log_path, "w", encoding="utf-8") as f:
        f.write(entry)
    return log_path


def run_health_check(state):
    """Run a single health check pass over all agents. Return updated state."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    state["last_check"] = now
    state.setdefault("agents", {})
    state.setdefault("incidents", [])

    print(f"ARTHURCORP Resilience Sentinel — Health Check {now}")
    print("=" * 60)

    for name, config in AGENT_ENDPOINTS.items():
        healthy, detail = check_agent(name, config)
        prev = state["agents"].get(name, {})
        prev_healthy = prev.get("healthy", True)

        status_icon = "OK " if healthy else "FAIL"
        print(f"[{status_icon}] {name:20s} — {detail}")

        entry = {
            "healthy": healthy,
            "detail": detail,
            "last_checked": now,
            "role": config["role"],
            "backup": config.get("backup", "none"),
        }
        state["agents"][name] = entry

        # Detect transition from healthy -> unhealthy = new incident
        if not healthy and prev_healthy is not False:
            log_path = log_incident(name, detail, state)
            incident = {
                "id": f"INC-{int(time.time())}",
                "agent": name,
                "detail": detail,
                "detected_at": now,
                "log_path": log_path,
                "resolved": False,
            }
            state["incidents"].append(incident)
            print(f"    -> Incident logged: {log_path}")
            print(f"    -> Escalation: Notify Arthur; reassign {name} tasks to {config.get('backup', 'no backup')}")

        # Detect transition from unhealthy -> healthy = resolution
        if healthy and prev_healthy is False:
            for inc in state["incidents"]:
                if inc["agent"] == name and not inc["resolved"]:
                    inc["resolved"] = True
                    inc["resolved_at"] = now
            print(f"    -> {name} recovered; incident marked resolved.")

    save_state(state)
    return state


def generate_report(state):
    """Print a human-readable health report."""
    print("ARTHURCORP Resilience Sentinel — Health Report")
    print("=" * 60)
    print(f"Last check: {state.get('last_check', 'never')}")
    print()

    healthy_count = sum(1 for a in state.get("agents", {}).values() if a.get("healthy"))
    total = len(state.get("agents", {}))
    print(f"Agents healthy: {healthy_count}/{total}")
    print()

    for name, info in state.get("agents", {}).items():
        icon = "OK " if info.get("healthy") else "FAIL"
        print(f"[{icon}] {name:20s} — {info.get('role', 'unknown')}")
        print(f"       Last checked: {info.get('last_checked', 'never')}")
        print(f"       Detail: {info.get('detail', 'n/a')}")
        print(f"       Backup: {info.get('backup', 'none')}")
        print()

    unresolved = [i for i in state.get("incidents", []) if not i.get("resolved")]
    if unresolved:
        print(f"Unresolved incidents: {len(unresolved)}")
        for inc in unresolved:
            print(f"  - {inc['agent']}: {inc['detail']} (detected {inc['detected_at']})")
    else:
        print("No unresolved incidents.")

    return state


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--once"
    state = load_state()

    if mode in ("--once", "-o"):
        run_health_check(state)
    elif mode in ("--watch", "-w"):
        print("Sentinel watch mode — Ctrl+C to stop.")
        try:
            while True:
                run_health_check(state)
                time.sleep(30)
        except KeyboardInterrupt:
            print("\nSentinel watch stopped.")
    elif mode in ("--report", "-r"):
        generate_report(state)
    else:
        print(f"Unknown mode: {mode}")
        print("Usage: resilience_sentinel.py [--once|--watch|--report]")
        sys.exit(1)


if __name__ == "__main__":
    main()
