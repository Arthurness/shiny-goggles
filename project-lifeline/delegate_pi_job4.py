#!/usr/bin/env python3
import json
import urllib.request
import uuid

prompt = ("TASK FROM HERMES — PROJECT LIFELINE — REAL WORK ASSIGNMENT\n\n"
          "You are Pi, ARTHURCORP Lightweight Coding & Technical Specialist.\n\n"
          "TASK: Verify the LIFELINE supervisor can start and all API endpoints respond correctly. Create a verification report.\n\n"
          "DELIVERABLE: Create /root/ai-workspace/project-lifeline/pi_verification_report.md\n\n"
          "Verify these endpoints by checking the files:\n"
          "1. /root/ai-workspace/project-lifeline/supervisor.py — LIFELINE supervisor daemon\n"
          "2. /root/ai-workspace/project-lifeline/rate_limit_detector.py — HTTP error detection\n"
          "3. /root/ai-workspace/project-lifeline/circuit_breaker.py — Circuit breaker pattern\n"
          "4. /root/ai-workspace/project-lifeline/retry_scheduler.py — Retry scheduling\n"
          "5. /root/ai-workspace/project-lifeline/recovery_detector.py — Provider recovery detection\n"
          "6. /root/ai-workspace/project-lifeline/safe_recovery.py — Safe task recovery\n"
          "7. /root/ai-workspace/project-lifeline/provider_registry.py — Provider registry\n"
          "8. /root/ai-workspace/project-lifeline/capability_matcher.py — Capability matching\n"
          "9. /root/ai-workspace/project-lifeline/cost_control.py — Cost controls\n"
          "10. /root/ai-workspace/project-lifeline/fallback_router.py — Fallback routing\n"
          "11. /root/ai-workspace/project-lifeline/fallback_reporting.py — Fallback reporting\n\n"
          "For each file, record: file path, whether it exists, number of classes, functions, imports, and lines.\n"
          "Provide a technical assessment of the code quality.\n\n"
          "Write the report directly to /root/ai-workspace/project-lifeline/pi_verification_report.md using Python stdlib file operations.\n"
          "Report what file was created.")

payload = {
    "jsonrpc": "2.0",
    "id": str(uuid.uuid4()),
    "params": {
        "message": {
            "messageId": str(uuid.uuid4()),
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
