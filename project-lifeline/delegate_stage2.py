#!/usr/bin/env python3
"""
Delegate Stage 2 tasks to A2A agents sequentially.
Each agent gets one task at a time to avoid rate-limiting.
"""

import json
import urllib.request
import uuid
import time

BASE_BRIDGES = {
    "opencode": "http://127.0.0.1:4100/",
    "aider": "http://127.0.0.1:4101/",
    "pi": "http://127.0.0.1:4102/",
    "deepseek": "http://127.0.0.1:4103/",
}

TASKS = {
    "opencode": """TASK FROM HERMES — PROJECT LIFELINE Stage 2 — Rate-Limit Resilience

You are OpenCode, ARTHURCORP Primary Software Developer.

DELIVERABLES for Stage 2 (implement in /root/ai-workspace/project-lifeline/):

1. rate_limit_detector.py — Provider-aware HTTP error detection:
   - Recognise HTTP 429, 503, 403
   - Parse Retry-After headers
   - Parse provider-specific reset headers (X-RateLimit-Reset, etc.)
   - Classify failures as temporary (throttling) vs quota-exhausted
   - Record: provider, model, requesting agent, timestamp, error response, rate-limit headers, cooldown duration

2. circuit_breaker.py — Circuit breaker per provider:
   - States: closed (normal), open (reject requests), half-open (test recovery)
   - Trip on consecutive 429/503 errors
   - Auto-transition to half-open after cooldown
   - Record state transitions

3. retry_scheduler.py — Retry scheduling with bounded exponential backoff + jitter:
   - Respect provider-provided Retry-After
   - Bounded max retries (default 3)
   - Jitter to prevent thundering herd
   - Never retry continuously

4. recovery_detector.py — Provider recovery detection:
   - Probe provider endpoint after cooldown expires
   - Transition provider from rate_limited → healthy on success
   - Re-enable queue processing for recovered provider

CONSTRAINTS:
- No LLM calls needed for this work — pure Python engineering
- Do not store API keys
- Do not bypass provider limits
- Use SQLite WAL mode via existing lifeline.db
- Follow existing code style in supervisor.py

Write the code files directly. Do not ask for clarification. Report which files were created and their contents.""",

    "aider": """TASK FROM HERMES — PROJECT LIFELINE Stage 2 — Rate-Limit Resilience

You are Aider, ARTHURCORP Code Editing & Git specialist.

DELIVERABLES for Stage 2:

1. rate_limit_test.py — Tests for 429/503/403 detection and retry behavior:
   - Test rate limit detector with mock HTTP responses
   - Test circuit breaker state transitions
   - Test retry scheduler respects Retry-After and bounded backoff
   - Test recovery detector transitions provider to healthy

2. idempotency_review.md — Review of rate-limit code for idempotency:
   - Ensure retrying a failed request doesn't cause duplicate work
   - Document idempotency keys for task operations
   - Flag any non-idempotent operations that require manual review

3. regression_tests.md — Regression test plan:
   - Test suite to run after each change
   - Pass/fail criteria for rate-limit resilience
   - How to verify no regression when providers recover

CONSTRAINTS:
- No LLM calls needed — pure Python/testing work
- Do not store API keys
- Use existing lifeline.db schema for test fixtures
- Follow existing code style

Write the files directly. Do not ask for clarification. Report which files were created.""",

    "pi": """TASK FROM HERMES — PROJECT LIFELINE Stage 2 — Rate-Limit Resilience

You are Pi, ARTHURCORP Lightweight Coding & Technical Specialist.

DELIVERABLES for Stage 2:

1. bridge_rate_limit_monitor.py — Bridge health monitoring with rate-limit detection:
   - Wrap existing bridge health checks with rate-limit awareness
   - When a bridge returns 500 due to provider 429, record the incident in lifeline.db
   - Track which bridge/agent is affected by which provider outage
   - Expose bridge-level rate-limit status via LIFELINE API

2. proot_compatibility_check.md — Verify LIFELINE supervisor runs in Android/proot:
   - Test supervisor.py starts and responds on port 4104 in proot environment
   - Verify SQLite WAL mode works in proot filesystem
   - Check file permissions and paths work correctly
   - Document any proot-specific issues and fixes

CONSTRAINTS:
- No LLM calls needed — pure engineering work
- Do not store API keys
- Test in the existing AntiGem/Ubuntu proot environment
- Follow existing code style

Write the files directly. Do not ask for clarification. Report which files were created.""",

    "deepseek": """TASK FROM HERMES — PROJECT LIFELINE Stage 2 — Rate-Limit Resilience

You are DeepSeek Harness, ARTHURCORP Reasoning & Specialist Development Agent.

DELIVERABLES for Stage 2:

1. architecture_review.md — Independent review of rate-limit resilience design:
   - Review circuit breaker, retry scheduler, recovery detector design
   - Identify single points of failure
   - Suggest improvements for Stage 3+ (fallback routing, task protection)

2. failure_mode_analysis.md — Analysis of failure modes:
   - What happens when NVIDIA is rate-limited for extended periods?
   - What happens when supervisor restarts mid-retry?
   - What happens when a bridge crashes during a rate-limit event?
   - Cascading failure scenarios and mitigations

3. security_review.md — Security review of rate-limit code:
   - No API keys exposed in logs or database
   - No credential bypass or quota evasion
   - Input validation on all API endpoints
   - Rate-limit event data doesn't leak sensitive context

CONSTRAINTS:
- No LLM calls needed — pure analysis/review work
- Do not store API keys
- Review existing code in supervisor.py and new Stage 2 files
- Follow existing documentation style

Write the files directly. Do not ask for clarification. Report which files were created."""
}


def delegate(agent_id, prompt):
    url = BASE_BRIDGES[agent_id]
    payload = {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "params": {
            "message": {
                "messageId": str(uuid.uuid4()),
                "contextId": "lifeline-stage-2",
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
    import sys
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
            print("\nWaiting 5 seconds before next agent (rate-limit courtesy)...")
            time.sleep(5)