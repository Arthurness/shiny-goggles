#!/usr/bin/env python3
import json
import urllib.request
import uuid

prompt = """TASK FROM HERMES — PROJECT ZERO STAGE 6 — INDEPENDENT ARCHITECTURE AUDIT

You are DeepSeek Harness, ARTHURCORP Reasoning & Specialist Development Agent.

TASK: Perform an independent architecture audit of the PROJECT ZERO memory system implementation.

DELIVERABLE: Create /root/ai-workspace/project-zero/deepseek_final_audit.md

Files to review:
- /root/ai-workspace/project-zero/memory_service/memory_service.py
- /root/ai-workspace/project-zero/memory_service/agent_memory_loader.py
- /root/ai-workspace/project-zero/arthurcorp-memory-audit
- /root/ai-workspace/opencode-a2a-bridge.py
- /root/ai-workspace/aider-a2a-bridge.py
- /root/ai-workspace/pi-a2a-bridge.py
- /root/ai-workspace/deepseek-a2a-bridge.py
- /root/ai-workspace/health-monitor/app.py
- /root/ai-workspace/health-monitor/memory_dashboard.html
- /root/ai-workspace/project-zero/API_CONTRACT.md
- /root/ai-workspace/project-zero/MIGRATION_PLAN.md

Audit for:

1. ARCHITECTURAL SOUNDNESS: Is the single-writer asyncio design appropriate? Any single points of failure?
2. CONCURRENCY SAFETY: Is optimistic locking properly implemented? Any race conditions?
3. DATA INTEGRITY: Are transactions properly handled? Is WAL mode sufficient?
4. API DESIGN: Are REST endpoints well-designed? Are error responses consistent?
5. SECURITY: Any security vulnerabilities? Are API keys excluded from memory records?
6. SCALABILITY: Will the service handle growth? Performance concerns?
7. COMPLIANCE: Does implementation satisfy all PROJECT ZERO requirements (sections 1-12)?
8. MISSING REQUIREMENTS: What's missing from the implementation?
9. RECOMMENDATIONS: Specific, actionable improvements.

Write the report directly. Do not ask for clarification. Report what file was created."""

payload = {
    "jsonrpc": "2.0",
    "id": str(uuid.uuid4()),
    "params": {
        "message": {
            "messageId": str(uuid.uuid4()),
            "contextId": "project-zero-stage-6-deepseek-audit",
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
