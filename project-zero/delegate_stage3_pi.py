#!/usr/bin/env python3
import json
import urllib.request
import uuid

prompt = """TASK FROM HERMES — PROJECT ZERO STAGE 3 — REAL WORK ASSIGNMENT

You are Pi, ARTHURCORP Lightweight Coding & Technical Specialist.

TASK: Implement automatic startup memory loading for all five ARTHURCORP agents. Create integration modules that each A2A bridge can use to load memory from the central memory service at startup.

DELIVERABLE: Create /root/ai-workspace/project-zero/memory_service/agent_memory_loader.py

This module should provide:

1. load_agent_memory(agent_id: str) -> dict
   - Loads organizational memory (ARTHURCORP_TEAM_MEMORY.md)
   - Loads project memory (PROJECT_MEMORY.md for project-zero)
   - Loads individual agent memory (memory/agent-<id>.md)
   - Returns combined memory as a structured dict
   - Falls back to file reads if memory service is unavailable

2. load_agent_memory_from_service(agent_id: str, project_id: str = "project-zero") -> dict
   - Queries the memory service REST API (http://127.0.0.1:4105/api/v1/)
   - Gets all memory records for the agent across org, project, and agent layers
   - Returns structured memory dict

3. format_memory_for_prompt(memory: dict) -> str
   - Formats loaded memory into a text block suitable for prepending to agent prompts
   - Includes sections: ORGANIZATION, PROJECT, AGENT, SESSION
   - Clearly labeled sections

4. verify_memory_loaded(agent_id: str) -> bool
   - Checks that memory files exist and are readable
   - Verifies memory service is reachable
   - Returns True if memory can be loaded, False otherwise

5. get_memory_status() -> dict
   - Returns health status of memory service
   - Returns status of each agent's memory files
   - Returns last sync timestamp

IMPLEMENTATION REQUIREMENTS:
- Use only Python standard library (urllib, json, os, pathlib, datetime)
- No external dependencies
- Handle errors gracefully (service unavailable, file not found, etc.)
- All functions return structured data, never raise unhandled exceptions
- Include docstrings and type hints

Also create:
- /root/ai-workspace/project-zero/memory_service/test_agent_memory_loader.py — test script that verifies all functions work

Write all files directly. Do not ask for clarification. Report what was created and verify the test script passes."""

payload = {
    "jsonrpc": "2.0",
    "id": str(uuid.uuid4()),
    "params": {
        "message": {
            "messageId": str(uuid.uuid4()),
            "contextId": "project-zero-stage-3",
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
