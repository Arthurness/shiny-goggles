#!/usr/bin/env python3
import json
import urllib.request
import uuid

prompt = ("TASK FROM HERMES — PROJECT LIFELINE — REAL WORK ASSIGNMENT\n\n"
          "You are Aider, ARTHURCORP Code Editing & Git specialist.\n\n"
          "TASK: Review LIFELINE Python files for correctness, idempotency, and retry safety. Write a review report.\n\n"
          "DELIVERABLE: Create /root/ai-workspace/project-lifeline/aider_review_report.md\n\n"
          "Review these files in /root/ai-workspace/project-lifeline/:\n"
          "- rate_limit_detector.py\n"
          "- circuit_breaker.py\n"
          "- retry_scheduler.py\n"
          "- recovery_detector.py\n"
          "- safe_recovery.py\n"
          "- provider_registry.py\n"
          "- capability_matcher.py\n"
          "- cost_control.py\n"
          "- fallback_router.py\n"
          "- fallback_reporting.py\n"
          "- supervisor.py\n\n"
          "Read each file and check for:\n"
          "1. Idempotency — can the same operation be repeated safely?\n"
          "2. Retry safety — are retries bounded? Exponential backoff with jitter?\n"
          "3. Transaction safety — are database writes atomic?\n"
          "4. Error handling — are all exceptions caught?\n"
          "5. No API keys stored — are credentials excluded?\n"
          "6. No continuous retry — is there a max retry limit?\n"
          "7. No silent failures — are errors logged?\n\n"
          "Write the report directly to /root/ai-workspace/project-lifeline/aider_review_report.md using only Python stdlib (no aider module needed). Then report what file was created.")

payload = {
    "jsonrpc": "2.0",
    "id": str(uuid.uuid4()),
    "params": {
        "message": {
            "messageId": str(uuid.uuid4()),
            "contextId": "lifeline-job-002",
            "role": "USER",
            "parts": [{"text": prompt}]
        }
    }
}

data = json.dumps(payload).encode()
req = urllib.request.Request("http://127.0.0.1:4101/", data=data, headers={"Content-Type": "application/json"})
try:
    with urllib.request.urlopen(req, timeout=120) as r:
        body = json.loads(r.read().decode())
        print("Aider response:", json.dumps(body, indent=2)[:3000])
except Exception as e:
    print(f"Aider error: {e}")
    if hasattr(e, "read"):
        print(e.read().decode()[:500])
