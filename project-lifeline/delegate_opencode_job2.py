#!/usr/bin/env python3
import json
import urllib.request

prompt = "TASK FROM HERMES — PROJECT LIFELINE — REAL WORK ASSIGNMENT\n\nYou are OpenCode, ARTHURCORP Primary Software Developer.\n\nTASK: Create a health-check script for the LIFELINE supervisor that monitors all ARTHURCORP services and reports their status.\n\nDELIVERABLE: Create /root/ai-workspace/project-lifeline/SCRIPTS/health-check-all.py\n\nThe script must:\n1. Check OpenCode server at http://127.0.0.1:4096/ (HTTP 200 = healthy)\n2. Check all 4 A2A bridges at their /.well-known/agent-card.json endpoints (ports 4100-4103)\n3. Check LIFELINE supervisor at http://127.0.0.1:4104/health\n4. Check Control Centre at http://127.0.0.1:4110/\n5. Output a JSON report with: timestamp, overall status, per-service status (online/offline), latency_ms for each\n6. Exit code 0 if all services healthy, exit code 1 if any service down\n7. Use only Python standard library (urllib, json, time, socket)\n\nWrite the file directly. Do not ask for clarification. Report what file was created and verify it runs correctly."

payload = {
    "jsonrpc": "2.0",
    "id": str(__import__('uuid').uuid4()),
    "params": {
        "message": {
            "messageId": str(__import__('uuid').uuid4()),
            "contextId": "lifeline-job-001",
            "role": "USER",
            "parts": [{"text": prompt}]
        }
    }
}

data = json.dumps(payload).encode()
req = urllib.request.Request("http://127.0.0.1:4100/", data=data, headers={"Content-Type": "application/json"})
try:
    with urllib.request.urlopen(req, timeout=120) as r:
        body = json.loads(r.read().decode())
        print("OpenCode response:", json.dumps(body, indent=2)[:3000])
except Exception as e:
    print(f"OpenCode error: {e}")
    if hasattr(e, "read"):
        print(e.read().decode()[:500])
