#!/usr/bin/env python3
import json
import urllib.request
import uuid

prompt = """TASK FROM HERMES — PROJECT ZERO STAGE 5 — REAL WORK ASSIGNMENT

You are OpenCode, ARTHURCORP Primary Software Developer.

TASK: Build the Control Centre Memory Management dashboard HTML page. The memory API proxy is already active at http://127.0.0.1:4110/api/memory/*. You need to create HTML pages that display memory system status.

DELIVERABLE: Create /root/ai-workspace/health-monitor/memory_dashboard.html

This HTML page should:

1. Fetch data from these Control Centre API endpoints:
   - GET http://127.0.0.1:4110/api/memory/health — service health
   - GET http://127.0.0.1:4110/api/memory/stats — service statistics
   - GET http://127.0.0.1:4110/api/memory/records?page_size=20 — recent memory records
   - GET http://127.0.0.1:4110/api/memory/conflicts — unresolved conflicts

2. Display:
   - Memory service health status (healthy/unhealthy)
   - Record counts (total, by type)
   - Recent records table (title, type, agent, timestamp, status)
   - Conflict count and details
   - Version count
   - Event count

3. Include:
   - Auto-refresh every 30 seconds
   - Clean, professional styling (CSS)
   - Error handling if API is unreachable
   - "Refresh" button for manual reload
   - Navigation back to main Control Centre

4. Technical:
   - Single HTML file with embedded CSS and JavaScript
   - Use fetch() API for HTTP requests
   - No external dependencies
   - Works in any modern browser

Also update /root/ai-workspace/health-monitor/app.py to serve this page at /memory route:
- Add a route: if path == "/memory": serve memory_dashboard.html

Write all files directly. Do not ask for clarification. Report what was created and verify the HTML file is valid."""

payload = {
    "jsonrpc": "2.0",
    "id": str(uuid.uuid4()),
    "params": {
        "message": {
            "messageId": str(uuid.uuid4()),
            "contextId": "project-zero-stage-5-opencode-dashboard",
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
