#!/usr/bin/env python3
import json
import urllib.request
import uuid

prompt = """TASK FROM HERMES — PROJECT ZERO STAGE 6 — TECHNICAL VERIFICATION

You are Pi, ARTHURCORP Lightweight Coding & Technical Specialist.

TASK: Perform technical verification of the PROJECT ZERO memory system. Verify all files exist, services are running, and the memory infrastructure is functioning correctly.

DELIVERABLE: Create /root/ai-workspace/project-zero/pi_verification_report.md

Verify the following:

1. FILE EXISTENCE: Check that all PROJECT ZERO files exist:
   - /root/ai-workspace/project-zero/memory_service/memory_service.py
   - /root/ai-workspace/project-zero/memory_service/agent_memory_loader.py
   - /root/ai-workspace/project-zero/memory_service/test_memory_service.py
   - /root/ai-workspace/project-zero/memory_service/test_agent_memory_loader.py
   - /root/ai-workspace/project-zero/arthurcorp-memory-audit
   - /root/ai-workspace/project-zero/API_CONTRACT.md
   - /root/ai-workspace/project-zero/MIGRATION_PLAN.md
   - /root/ai-workspace/health-monitor/memory_dashboard.html

2. SERVICE RUNNING: Verify all services are responding:
   - Memory Service: http://127.0.0.1:4105/api/v1/health
   - Control Centre: http://127.0.0.1:4110/
   - Memory Dashboard: http://127.0.0.1:4110/memory
   - Memory API via CC: http://127.0.0.1:4110/api/memory/health
   - All 4 A2A bridges (ports 4100-4103)

3. MEMORY SERVICE FUNCTIONALITY: Test that the memory service can:
   - Create a record
   - Read a record
   - Query records
   - Handle conflicts endpoint

4. BRIDGE MEMORY INTEGRATION: Verify each bridge loads memory:
   - Check that each bridge file contains _ms_get and _ms_create_record functions
   - Check that each bridge file contains load_memory_files function
   - Check that each bridge file contains extract_and_apply_memory_updates function

Write the verification report directly. Do not ask for clarification. Report what file was created."""

payload = {
    "jsonrpc": "2.0",
    "id": str(uuid.uuid4()),
    "params": {
        "message": {
            "messageId": str(uuid.uuid4()),
            "contextId": "project-zero-stage-6-pi-verification",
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
