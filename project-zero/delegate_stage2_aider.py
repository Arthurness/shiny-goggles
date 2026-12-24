#!/usr/bin/env python3
import json
import urllib.request
import uuid

prompt = """TASK FROM HERMES — PROJECT ZERO STAGE 2 — REAL WORK ASSIGNMENT

You are Aider, ARTHURCORP Code Editing, Refactoring & Git Specialist.

TASK: Review the PROJECT ZERO memory service for reliability, transaction safety, idempotency, and concurrency correctness. Write a comprehensive review report.

DELIVERABLE: Create /root/ai-workspace/project-zero/aider_reliability_review.md

Review these files:
- /root/ai-workspace/project-zero/memory_service/memory_service.py (full implementation)
- /root/ai-workspace/project-zero/memory_service/start-memory-service.sh
- /root/ai-workspace/project-zero/memory_service/stop-memory-service.sh
- /root/ai-workspace/project-zero/memory_service/test_memory_service.py

Review for:

1. TRANSACTION SAFETY: Are all database writes atomic? Are transactions properly committed/rolled back?
2. IDEMPOTENCY: Can the same operation be repeated safely? Are duplicate record creations prevented?
3. CONCURRENCY PROTECTION: Is optimistic locking properly implemented? Is the single-writer asyncio loop sufficient?
4. ERROR HANDLING: Are all exceptions caught appropriately? Are errors logged and reported?
5. API KEY SECURITY: Are no API keys or credentials stored in memory records?
6. NO CONTINUOUS RETRY: Are retries bounded? Is there a max retry limit?
7. NO SILENT FAILURES: Are all errors logged and returned to callers?
8. BACKUP AND RECOVERY: Is the backup strategy sound? Can the database be restored?
9. FILE FORMAT: Is the markdown front-matter parsing correct?
10. EDGE CASES: What happens with empty content, special characters, very large records?

Write the report directly. Do not ask for clarification. Report what file was created."""

payload = {
    "jsonrpc": "2.0",
    "id": str(uuid.uuid4()),
    "params": {
        "message": {
            "messageId": str(uuid.uuid4()),
            "contextId": "project-zero-stage-2",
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
