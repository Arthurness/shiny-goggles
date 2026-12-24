#!/usr/bin/env python3
import json
import urllib.request
import uuid

prompt = """TASK FROM HERMES — PROJECT ZERO STAGE 6 — CODE REVIEW

You are Aider, ARTHURCORP Code Editing, Refactoring & Git Specialist.

TASK: Perform a code review of the four A2A bridges that were modified to integrate with the central memory service.

DELIVERABLE: Create /root/ai-workspace/project-zero/aider_bridge_review.md

Files to review:
- /root/ai-workspace/opencode-a2a-bridge.py
- /root/ai-workspace/aider-a2a-bridge.py
- /root/ai-workspace/pi-a2a-bridge.py
- /root/ai-workspace/deepseek-a2a-bridge.py
- /root/ai-workspace/health-monitor/app.py (Control Centre)
- /root/ai-workspace/health-monitor/memory_dashboard.html

Review for:

1. MEMORY SERVICE INTEGRATION: Are _ms_get and _ms_create_record functions correct? Do they handle errors gracefully?
2. MEMORY FALLBACK: Does the code properly fall back to local files when memory service is unavailable?
3. MEMORY UPDATES: Are MEMORY_UPDATE blocks correctly extracted and submitted to both local files AND memory service?
4. ERROR HANDLING: Are all exceptions caught? Are errors logged and returned to callers?
5. NO API KEY LEAKAGE: Are NVIDIA API keys or other credentials excluded from memory records?
6. CONCURRENCY: Is there any risk of race conditions in the bridge code?
7. CODE QUALITY: Is the code consistent across all 4 bridges? Any duplication that should be refactored?
8. CONTROL CENTRE: Is the /memory route correctly added? Is the dashboard HTML valid?
9. MISSING FEATURES: What's missing from the integration?

Write the report directly. Do not ask for clarification. Report what file was created."""

payload = {
    "jsonrpc": "2.0",
    "id": str(uuid.uuid4()),
    "params": {
        "message": {
            "messageId": str(uuid.uuid4()),
            "contextId": "project-zero-stage-6-aider-review",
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
