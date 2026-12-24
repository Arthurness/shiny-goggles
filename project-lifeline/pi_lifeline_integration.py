#!/usr/bin/env python3
"""
LIFELINE Workshop Integration — Stage 5
Pi — Lightweight Coding & Technical Specialist

Integrates LIFELINE supervisor with ARTHURCORP workshop launcher:
- Adds LIFELINE health check to start-workshop.sh
- Android/proot compatibility verification for supervisor
- Degraded mode UI indicator in launcher
"""

import os
import sys
import subprocess
import json
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

WORKSPACE = Path(os.path.expanduser("~/ai-workspace"))
LIFELINE_DIR = WORKSPACE / "project-lifeline"
START_WORKSHOP = WORKSPACE / "start-workshop.sh"
SUPERVISOR_PY = LIFELINE_DIR / "supervisor.py"
START_SUPERVISOR = LIFELINE_DIR / "start-supervisor.sh"
STOP_SUPERVISOR = LIFELINE_DIR / "stop-supervisor.sh"

# ─── LIFELINE Health Check Function ──────────────────────────────────────────

def check_lifeline_health() -> Dict:
    """
    Check LIFELINE supervisor health via its /health endpoint.
    Returns dict with status, details, and readiness.
    """
    import urllib.request
    import urllib.error

    try:
        req = urllib.request.Request("http://127.0.0.1:4104/health")
        with urllib.request.urlopen(req, timeout=3) as response:
            data = json.loads(response.read().decode())
        return {
            "status": "healthy",
            "healthy": True,
            "details": data,
            "message": "LIFELINE supervisor responding"
        }
    except urllib.error.URLError as e:
        return {
            "status": "offline",
            "healthy": False,
            "details": {"error": str(e)},
            "message": "LIFELINE supervisor not responding"
        }
    except Exception as e:
        return {
            "status": "error",
            "healthy": False,
            "details": {"error": str(e)},
            "message": f"LIFELINE health check failed: {e}"
        }


def check_lifeline_readiness() -> Dict:
    """Check LIFELINE readiness via /ready endpoint."""
    import urllib.request
    import urllib.error

    try:
        req = urllib.request.Request("http://127.0.0.1:4104/ready")
        with urllib.request.urlopen(req, timeout=3) as response:
            data = json.loads(response.read().decode())
        return {
            "ready": data.get("ready", False),
            "checks": data.get("checks", {}),
            "message": "LIFELINE ready" if data.get("ready") else "LIFELINE not ready"
        }
    except Exception as e:
        return {
            "ready": False,
            "checks": {},
            "message": f"LIFELINE readiness check failed: {e}"
        }


def get_lifeline_status() -> Dict:
    """Get full LIFELINE status from /v1/status endpoint."""
    import urllib.request
    import urllib.error

    try:
        req = urllib.request.Request("http://127.0.0.1:4104/v1/status")
        with urllib.request.urlopen(req, timeout=5) as response:
            data = json.loads(response.read().decode())
        return {
            "status": "ok",
            "data": data
        }
    except Exception as e:
        return {
            "status": "error",
            "data": None,
            "error": str(e)
        }


# ─── Android/proot Compatibility Verification ─────────────────────────────────

def verify_proot_environment() -> Dict:
    """
    Verify Android/proot environment compatibility for LIFELINE supervisor.
    Checks:
    - proot-distro availability (if not already in proot)
    - Ubuntu distro installed (if not already in proot)
    - Python 3 available
    - SQLite3 available
    - Required ports accessible
    - LIFELINE files exist
    """
    checks = {}
    overall = True

    # Detect if we're already inside a proot environment
    in_proot = os.environ.get('container') == 'proot-distro' or os.environ.get('PROOT_L2S_DIR') is not None
    
    # Check proot-distro (only if not already in proot)
    if not in_proot:
        try:
            result = subprocess.run(
                ["proot-distro", "--version"],
                capture_output=True, text=True, timeout=5
            )
            checks["proot_distro"] = {
                "ok": result.returncode == 0,
                "version": result.stdout.strip() if result.returncode == 0 else result.stderr.strip()
            }
            if result.returncode != 0:
                overall = False
        except Exception as e:
            checks["proot_distro"] = {"ok": False, "error": str(e)}
            overall = False
    else:
        checks["proot_distro"] = {"ok": True, "version": "Already in proot environment", "skipped": True}

    # Check Ubuntu distro (only if not already in proot)
    if not in_proot:
        try:
            result = subprocess.run(
                ["proot-distro", "list"],
                capture_output=True, text=True, timeout=5
            )
            ubuntu_installed = "ubuntu" in result.stdout.lower()
            checks["ubuntu_distro"] = {
                "ok": ubuntu_installed,
                "installed": ubuntu_installed,
                "details": result.stdout.strip() if result.returncode == 0 else result.stderr.strip()
            }
            if not ubuntu_installed:
                overall = False
        except Exception as e:
            checks["ubuntu_distro"] = {"ok": False, "error": str(e)}
            overall = False
    else:
        checks["ubuntu_distro"] = {"ok": True, "installed": True, "details": "Running in proot environment (Termux/Android)", "skipped": True}

    # Check Python 3 (direct, not via proot-distro if already in proot)
    try:
        if in_proot:
            result = subprocess.run(["python3", "--version"], capture_output=True, text=True, timeout=5)
        else:
            result = subprocess.run(
                ["proot-distro", "login", "ubuntu", "--", "python3", "--version"],
                capture_output=True, text=True, timeout=10
            )
        checks["python3_proot"] = {
            "ok": result.returncode == 0,
            "version": result.stdout.strip() if result.returncode == 0 else result.stderr.strip()
        }
        if result.returncode != 0:
            overall = False
    except Exception as e:
        checks["python3_proot"] = {"ok": False, "error": str(e)}
        overall = False

    # Check SQLite3
    try:
        if in_proot:
            result = subprocess.run(["sqlite3", "--version"], capture_output=True, text=True, timeout=5)
        else:
            result = subprocess.run(
                ["proot-distro", "login", "ubuntu", "--", "sqlite3", "--version"],
                capture_output=True, text=True, timeout=10
            )
        checks["sqlite3_proot"] = {
            "ok": result.returncode == 0,
            "version": result.stdout.strip() if result.returncode == 0 else result.stderr.strip()
        }
        if result.returncode != 0:
            overall = False
    except Exception as e:
        checks["sqlite3_proot"] = {"ok": False, "error": str(e)}
        overall = False

    # Check required ports (4104 for LIFELINE, 4110 for Control Centre)
    def check_port(port):
        import socket
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(1)
                return s.connect_ex(('127.0.0.1', port)) == 0
        except Exception:
            return False

    checks["port_4104_free"] = {"ok": not check_port(4104), "message": "Port 4104 available for LIFELINE"}
    checks["port_4110_free"] = {"ok": not check_port(4110), "message": "Port 4110 available for Control Centre"}

    # Check LIFELINE files exist
    required_files = [
        ("supervisor.py", SUPERVISOR_PY),
        ("start-supervisor.sh", START_SUPERVISOR),
        ("stop-supervisor.sh", STOP_SUPERVISOR),
    ]
    all_files_exist = True
    for name, path in required_files:
        exists = path.exists()
        checks[f"file_{name}"] = {"ok": exists, "path": str(path), "exists": exists}
        if not exists:
            all_files_exist = False
    checks["lifeline_files"] = {"ok": all_files_exist}

    return {
        "compatible": overall and all_files_exist,
        "in_proot_environment": in_proot,
        "checks": checks,
        "summary": "All checks passed" if (overall and all_files_exist) else "Some checks failed"
    }


# ─── start-workshop.sh Integration ────────────────────────────────────────────

def generate_lifeline_workshop_section() -> str:
    """
    Generate the LIFELINE section to add to start-workshop.sh.
    This section:
    1. Verifies proot environment
    2. Starts LIFELINE supervisor if not running
    3. Reports LIFELINE status in workshop summary
    """
    return '''
# ─── LIFELINE Supervisor (Stage 5 Integration) ─────────────────────────────
echo "Checking LIFELINE supervisor..."

LIFELINE_STATUS="$(python3 -c "
import urllib.request, json, sys
try:
    req = urllib.request.Request('http://127.0.0.1:4104/health')
    with urllib.request.urlopen(req, timeout=3) as r:
        data = json.loads(r.read().decode())
    print('healthy' if data.get('status') == 'healthy' else 'unhealthy')
except:
    print('offline')
" 2>/dev/null || echo 'offline')"

if [ "$LIFELINE_STATUS" = "healthy" ]; then
    echo "LIFELINE supervisor already running."
else
    echo "Starting LIFELINE supervisor..."
    if [ -f "$HOME/ai-workspace/project-lifeline/start-supervisor.sh" ]; then
        bash "$HOME/ai-workspace/project-lifeline/start-supervisor.sh"
    else
        echo "WARNING: LIFELINE start-supervisor.sh not found"
    fi
fi

# Verify LIFELINE readiness
for i in {1..5}; do
    READY="$(python3 -c "
import urllib.request, json
try:
    req = urllib.request.Request('http://127.0.0.1:4104/ready')
    with urllib.request.urlopen(req, timeout=3) as r:
        data = json.loads(r.read().decode())
    print('ready' if data.get('ready') else 'not_ready')
except:
    print('error')
" 2>/dev/null || echo 'error')"
    if [ "$READY" = "ready" ]; then
        echo "LIFELINE supervisor ready."
        break
    fi
    sleep 1
done
if [ "$READY" != "ready" ]; then
    echo "WARNING: LIFELINE supervisor not fully ready (degraded mode may apply)"
fi
'''


def inject_lifeline_into_start_workshop(backup: bool = True) -> bool:
    """
    Inject LIFELINE health check into start-workshop.sh.
    Places it after the DeepSeek Harness bridge startup and before the final summary.
    """
    if not START_WORKSHOP.exists():
        print(f"ERROR: {START_WORKSHOP} not found")
        return False

    content = START_WORKSHOP.read_text()

    # Backup
    if backup:
        backup_path = START_WORKSHOP.with_suffix(START_WORKSHOP.suffix + ".lifeline-backup")
        backup_path.write_text(content)
        print(f"Backed up original to {backup_path}")

    # Check if already injected
    if "LIFELINE Supervisor (Stage 5 Integration)" in content:
        print("LIFELINE section already present in start-workshop.sh")
        return True

    # Find injection point: after DeepSeek Harness bridge startup, before "===== WORKSHOP STARTUP SENT ====="
    injection_marker = "===== WORKSHOP STARTUP SENT ====="
    idx = content.find(injection_marker)
    if idx == -1:
        print("ERROR: Could not find injection marker in start-workshop.sh")
        return False

    lifeline_section = generate_lifeline_workshop_section()
    new_content = content[:idx] + lifeline_section + "\n" + content[idx:]

    START_WORKSHOP.write_text(new_content)
    print("LIFELINE section injected into start-workshop.sh")
    return True


# ─── Degraded Mode UI Indicator ──────────────────────────────────────────────

def generate_degraded_mode_indicator() -> str:
    """
    Generate a shell function to display degraded mode indicator in launcher.
    Can be sourced or called from start-workshop.sh.
    """
    return '''
# ─── LIFELINE Degraded Mode Indicator ──────────────────────────────────────
lifeline_degraded_indicator() {
    local degraded_status
    degraded_status="$(python3 -c "
import urllib.request, json, sys
try:
    req = urllib.request.Request('http://127.0.0.1:4104/v1/status')
    with urllib.request.urlopen(req, timeout=3) as r:
        data = json.loads(r.read().decode())
    degraded = data.get('degraded_mode', False)
    reason = data.get('degraded_reason', '')
    print('1' if degraded else '0')
    if degraded and reason:
        print(reason)
except:
    print('0')
" 2>/dev/null)"

    local is_degraded=$(echo "$degraded_status" | head -1)
    local reason=$(echo "$degraded_status" | tail -1)

    if [ "$is_degraded" = "1" ]; then
        echo
        echo "╔══════════════════════════════════════════════════════════════════════╗"
        echo "║  ⚠  LIFELINE DEGRADED MODE ACTIVE                                     ║"
        echo "║  Reason: ${reason:-"unknown"} $(printf '%*s' $((64 - ${#reason})) '')║"
        echo "║  Some AI providers unavailable — tasks queued for recovery            ║"
        echo "║  Check Control Centre (port 4110) for details                         ║"
        echo "╚══════════════════════════════════════════════════════════════════════╝"
        echo
    fi
}
'''


# ─── Main Integration Function ──────────────────────────────────────────────

def run_integration() -> Dict:
    """
    Run full LIFELINE workshop integration.
    Returns status report.
    """
    results = {
        "proot_verification": verify_proot_environment(),
        "start_workshop_injection": False,
        "degraded_indicator_added": False,
        "lifeline_health_check": check_lifeline_health(),
        "lifeline_readiness": check_lifeline_readiness(),
    }

    # Inject into start-workshop.sh
    results["start_workshop_injection"] = inject_lifeline_into_start_workshop()

    # Also add degraded mode indicator function
    if results["start_workshop_injection"]:
        content = START_WORKSHOP.read_text()
        if "lifeline_degraded_indicator" not in content:
            # Add the function definition near the top after the port_open function
            marker = "port_open() {"
            idx = content.find(marker)
            if idx != -1:
                # Find end of port_open function
                func_end = content.find("\n}", idx)
                if func_end != -1:
                    func_end = content.find("\n", func_end + 1)
                    new_content = content[:func_end] + generate_degraded_mode_indicator() + content[func_end:]
                    START_WORKSHOP.write_text(new_content)
                    results["degraded_indicator_added"] = True
                    print("Degraded mode indicator function added")

    return results


# ─── CLI Entry Point ─────────────────────────────────────────────────────────

def main():
    import argparse

    parser = argparse.ArgumentParser(description="LIFELINE Workshop Integration (Pi)")
    parser.add_argument("--verify-only", action="store_true", help="Only verify proot compatibility")
    parser.add_argument("--health-check", action="store_true", help="Only check LIFELINE health")
    parser.add_argument("--inject", action="store_true", help="Inject LIFELINE section into start-workshop.sh")
    parser.add_argument("--full", action="store_true", help="Run full integration (default)")
    parser.add_argument("--json", action="store_true", help="Output JSON")

    args = parser.parse_args()

    if args.verify_only:
        result = verify_proot_environment()
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(f"Compatible: {result['compatible']}")
            for k, v in result['checks'].items():
                status = "✓" if v.get('ok') else "✗"
                print(f"  {status} {k}: {v.get('message', v.get('version', v.get('error', 'ok')))}")
        return 0 if result['compatible'] else 1

    if args.health_check:
        health = check_lifeline_health()
        ready = check_lifeline_readiness()
        result = {"health": health, "readiness": ready}
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(f"Health: {health['status']} - {health['message']}")
            print(f"Ready:  {ready['ready']} - {ready['message']}")
        return 0 if health['healthy'] else 1

    if args.inject or args.full:
        result = run_integration()
        if args.json:
            print(json.dumps(result, indent=2, default=str))
        else:
            print("\n===== LIFELINE INTEGRATION REPORT =====")
            print(f"Proot Compatible: {result['proot_verification']['compatible']}")
            print(f"Start-workshop Injection: {'OK' if result['start_workshop_injection'] else 'FAILED'}")
            print(f"Degraded Indicator Added: {'OK' if result['degraded_indicator_added'] else 'SKIPPED'}")
            print(f"LIFELINE Health: {result['lifeline_health_check']['status']}")
            print(f"LIFELINE Ready: {result['lifeline_readiness']['ready']}")
        return 0

    # Default: full integration
    return main()


if __name__ == "__main__":
    sys.exit(main())