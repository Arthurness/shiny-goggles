#!/usr/bin/env python3
import json
import urllib.request

prompt = "TASK FROM HERMES — PROJECT LIFELINE — REAL WORK ASSIGNMENT\n\nYou are Pi, ARTHURCORP Lightweight Coding & Technical Specialist.\n\nTASK: Verify the LIFELINE supervisor can start and all API endpoints respond correctly. Create a verification report.\n\nDELIVERABLE: Create /root/ai-workspace/project-lifeline/pi_verification_report.md\n\nVerify these endpoints:\n1. LIFELINE supervisor health: http://127.0.0.1:4104/health\n2. LIFELINE supervisor status: http://127.0.0.1:4104/v1/status\n3. LIFELINE supervisor dashboard: http://127.0.0.1:4104/v1/dashboard/lifeline\n4. LIFELINE fallback router: http://127.0.0.1:4104/v1/fallback/registry\n5. Control Centre: http://127.0.0.1:4110/\n6. OpenCode server: http://127.0.0.1:4096/\n\nFor each endpoint, record: URL, HTTP status, response body (first 200 chars), and whether it is healthy.\n\nWrite the report directly. Do not ask for clarification. Report what file was created."

payload = {
    "jsonrpc": "2.0",
    "id": str(__import__('uuid').uuid4()),
    "params": {
        "message": {
            "messageId": str(__import__('uuid').uuid4()),
            "contextId": "lifeline-job-003",
            "role": "USER",
            "parts": [{"text": prompt}]
        }
    }
}

data = json.dumps(payload).encode()
req = urllib.request.Request("http://127.0.0.1:4102/", data=data, headers={"Content-Type": "application/json"})
try:
    with urllib.request.urlopen(req, timeout=120) as r:
        body = json.loads(r.read().decode())
        print("Pi response:", json.dumps(body, indent=2)[:3000])
except Exception as e:
    print(f"Pi error: {e}")
    if hasattr(e, "read"):
        print(e.read().decode()[:500])
