#!/usr/bin/env python3
import json
import urllib.request
import uuid

prompt = ("TASK FROM HERMES — PROJECT LIFELINE — REAL WORK ASSIGNMENT\n\n"
          "You are DeepSeek Harness, ARTHURCORP Reasoning & Specialist Development Agent.\n\n"
          "TASK: Perform an independent architecture review of the LIFELINE supervisor and rate-limit resilience components.\n\n"
          "DELIVERABLE: Create /root/ai-workspace/project-lifeline/deepseek_architecture_review.md\n\n"
          "Review these components:\n"
          "1. /root/ai-workspace/project-lifeline/supervisor.py — Main supervisor daemon\n"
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
          "Review for:\n"
          "1. Single points of failure\n"
          "2. Cascading failure scenarios\n"
          "3. Security vulnerabilities\n"
          "4. Missing requirements\n"
          "5. Improvement recommendations\n\n"
          "Write the report directly to /root/ai-workspace/project-lifeline/deepseek_architecture_review.md.\n"
          "Report what file was created.")

payload = {
    "jsonrpc": "2.0",
    "id": str(uuid.uuid4()),
    "params": {
        "message": {
            "messageId": str(uuid.uuid4()),
            "contextId": "lifeline-job-004",
            "role": "USER",
            "parts": [{"text": prompt}]
        }
    }
}

data = json.dumps(payload).encode()
req = urllib.request.Request("http://127.0.0.1:4103/", data=data, headers={"Content-Type": "application/json"})
try:
    with urllib.request.urlopen(req, timeout=120) as r:
        body = json.loads(r.read().decode())
        print("DeepSeek response:", json.dumps(body, indent=2)[:3000])
except Exception as e:
    print(f"DeepSeek error: {e}")
    if hasattr(e, "read"):
        print(e.read().decode()[:500])
