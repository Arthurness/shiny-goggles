#!/usr/bin/env python3
"""
Delegate Stage 5-7 task to a specific A2A agent.
Usage: python delegate_stages57.py <agent_id>
"""

import json
import urllib.request
import uuid
import sys

BASE_BRIDGES = {
    "opencode": "http://127.0.0.1:4100/",
    "aider": "http://127.0.0.1:4101/",
    "pi": "http://127.0.0.1:4102/",
    "deepseek": "http://127.0.0.1:4103/",
}

TASKS = {
    "opencode": """TASK FROM HERMES — PROJECT LIFELINE Stages 5-7

You are OpenCode, ARTHURCORP Primary Software Developer.

DELIVERABLES (implement in /root/ai-workspace/project-lifeline/):

Stage 5 — Workshop Integration:
- opencode_lifeline_integration.py — Wire LIFELINE rate-limit detection into OpenCode bridge
  - When OpenCode server (4096) returns 429/503, bridge catches it and returns structured JSON-RPC error (code -32001) instead of HTTP 500
  - Add checkpoint before significant work via LIFELINE /v1/tasks/<id>/checkpoint
  - Preserve task state when provider rate-limits

Stage 6 — Control Centre API:
- lifeline_api_endpoints.py — Add LIFELINE API endpoints to serve dashboard data
  - Proxy /v1/dashboard/lifeline from supervisor (port 4104) to Control Centre (port 4110)
  - Ensure Control Centre can display LIFELINE data without Hermes

Stage 7 — E2E Failure Testing:
- e2e_test_report.md — Document end-to-end failure scenario testing
  - Simulate NVIDIA outage → verify supervisor preserves tasks, bridges return structured errors
  - Simulate bridge crash → verify supervisor detects and records incident
  - Verify degraded mode displays correctly on dashboard

CONSTRAINTS:
- No LLM calls needed — pure Python engineering
- Do not store API keys
- Do not bypass provider limits
- Follow existing code style
- All bridges currently return structured errors instead of 500 (verified working)

Write the code files directly. Do not ask for clarification.""",

    "aider": """TASK FROM HERMES — PROJECT LIFELINE Stages 5-7

You are Aider, ARTHURCORP Code Editing & Git specialist.

DELIVERABLES:

Stage 5 — Workshop Integration:
- aider_lifeline_integration.py — Add transaction safety around Aider edits
  - Checkpoint before significant file modifications via LIFELINE task queue
  - Idempotent retries — never repeat destructive operations without manual approval
  - Preserve task state on provider failure

Stage 7 — Regression Testing:
- regression_test_report.md — Regression tests for LIFELINE components
  - Test rate-limit detector with mock 429/503/403 responses
  - Test circuit breaker state transitions (closed→open→half-open→closed)
  - Test retry scheduler respects Retry-After and bounded backoff
  - Test fallback router queues when no alternatives available
  - Test cost controller blocks unauthorised paid inference

CONSTRAINTS:
- No LLM calls needed — pure Python/testing work
- Do not store API keys
- Use existing lifeline.db schema for test fixtures

Write the files directly.""",

    "pi": """TASK FROM HERMES — PROJECT LIFELINE Stages 5-7

You are Pi, ARTHURCORP Lightweight Coding & Technical Specialist.

DELIVERABLES:

Stage 5 — Workshop Integration:
- pi_lifeline_integration.py — Bridge health monitoring integrated with launcher
  - Add LIFELINE health check to start-workshop.sh
  - Android/proot compatibility verification for supervisor
  - Degraded mode UI indicator in launcher

Stage 6 — Control Centre Dashboard:
- lifeline_dashboard.html — Add LIFELINE section to existing Control Centre (health-monitor/index.html port 4110)
  - Organisation health: overall status, provider availability, agent process status, bridge status, inference availability
  - Rate-limit monitor: 429 errors, affected provider, cooldown, recovery estimates
  - Task protection: active, checkpointed, interrupted, queued, awaiting recovery
  - Fallback system: primary model, alternative model, compatibility, reason, outcome
  - Recovery history: incidents, recovery actions, failed attempts, manual interventions
  - Dashboard must work without Hermes or external AI inference

CONSTRAINTS:
- No LLM calls needed — pure HTML/JS/CSS work
- Test in existing AntiGem/Ubuntu proot environment
- Follow existing code style

Write the files directly.""",

    "deepseek": """TASK FROM HERMES — PROJECT LIFELINE Stages 5-7

You are DeepSeek Harness, ARTHURCORP Reasoning & Specialist Development Agent.

DELIVERABLES:

Stage 5 — Architecture Review:
- integration_review.md — Independent review of LIFELINE workshop integration
  - Verify each agent integration is correct, safe, and complete
  - Identify single points of failure in integration design
  - Suggest improvements

Stage 7 — Independent Verification:
- verification_report.md — Independent verification of all LIFELINE failure scenarios
  - Test 429: supervisor detects, circuit breaker trips, tasks queued
  - Test 503: provider marked unavailable, degraded mode activates
  - Test quota exhaustion: no infinite retries, manual approval required
  - Test bridge crash: incident recorded, task preserved
  - Test supervisor restart: unfinished tasks reconciled on startup

CONSTRAINTS:
- No LLM calls needed — pure analysis/verification work
- Do not store API keys
- Review existing code in supervisor.py and Stage 4-5 files

Write the files directly."""
}


def delegate(agent_id, prompt):
    url = BASE_BRIDGES[agent_id]
    payload = {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "params": {
            "message": {
                "messageId": str(uuid.uuid4()),
                "contextId": "lifeline-stages-5-7",
                "role": "USER",
                "parts": [{"text": prompt}]
            }
        }
    }
    data = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = json.loads(r.read().decode())
            return body
    except Exception as e:
        return {"error": str(e), "agent": agent_id}


if __name__ == "__main__":
    if len(sys.argv) > 1:
        agents = [sys.argv[1]]
    else:
        agents = list(TASKS.keys())

    for agent_id in agents:
        print(f"\n=== Delegating to {agent_id} ===")
        result = delegate(agent_id, TASKS[agent_id])
        if "error" in result:
            print(f"FAILED: {result['error']}")
        else:
            result_text = ""
            if "result" in result:
                msg = result["result"].get("message", {})
                parts = msg.get("parts", [])
                for p in parts:
                    result_text += p.get("text", "")
            print(f"RESPONSE from {agent_id}:\n{result_text[:3000]}")
        if agent_id != agents[-1]:
            print("\nWaiting 5 seconds (rate-limit courtesy)...")
            import time
            time.sleep(5)