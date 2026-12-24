#!/usr/bin/env python3
"""
Delegate Stage 4 task to a specific A2A agent.
Usage: python delegate_stage4.py <agent_id>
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
    "opencode": """TASK FROM HERMES — PROJECT LIFELINE Stage 4 — Fallback Routing

You are OpenCode, ARTHURCORP Primary Software Developer.

DELIVERABLES for Stage 4 (implement in /root/ai-workspace/project-lifeline/):

1. provider_registry.py — Inference provider registry:
   - Store provider identifier, model identifiers, API endpoint, auth configuration status, known capabilities, current health, rate-limit status, last successful request, last failure, cooldown, usage information
   - Do NOT expose API keys
   - Do NOT invent available models — only use genuinely configured providers
   - Load from existing configuration (start-workshop.sh, models.json, bridge configs)

2. capability_matcher.py — Capability-aware model matching:
   - Compare model capabilities against task requirements
   - Score compatibility (0.0 to 1.0)
   - Support capabilities: coding, reasoning, analysis, chat, completion
   - Flag when fallback model is inferior for critical tasks

3. fallback_router.py — Independent fallback routing mechanism:
   - When primary provider returns 429: identify affected provider, determine if model-specific or provider/account-wide
   - Check legitimately configured alternatives
   - Compare model capabilities
   - Check availability and applicable usage limits
   - Select eligible fallback if one exists
   - Inform requesting agent of the substitution
   - Record the result
   - Otherwise preserve the request in the queue
   - Do NOT silently substitute an inferior model for a critical task
   - Do NOT use multiple credentials/accounts to evade quotas
   - Do NOT initiate paid inference without Arthur's explicit authorisation

4. cost_control.py — Explicit cost controls:
   - Track usage per provider/model
   - Block paid inference without authorisation
   - Log all fallback decisions with cost impact

5. fallback_reporting.py — Fallback reporting:
   - Primary model, alternative model, compatibility status, reason for substitution, outcome
   - Record all fallback decisions in lifeline.db fallback_decisions table

CONSTRAINTS:
- No LLM calls needed — pure Python engineering
- Do not store API keys
- Do not bypass provider limits
- Use SQLite WAL mode via existing lifeline.db
- Follow existing code style in supervisor.py
- Integrate with existing ProviderManager, CircuitBreaker, RetryScheduler, RecoveryDetector

Write the code files directly. Do not ask for clarification. Report which files were created and their contents.""",

    "aider": """TASK FROM HERMES — PROJECT LIFELINE Stage 4 — Fallback Routing

You are Aider, ARTHURCORP Code Editing & Git specialist.

DELIVERABLES for Stage 4:

1. fallback_test.py — Regression tests for fallback routing:
   - Test provider registry loading from existing configuration
   - Test capability matcher scoring
   - Test fallback router selection logic (429 → alternative → queue)
   - Test cost control blocking unauthorised paid inference
   - Test fallback decision recording in database

2. cost_control_review.md — Review of fallback code for cost control correctness:
   - Verify no paid inference can be initiated without authorisation
   - Verify usage tracking is accurate
   - Verify no credential bypass or quota evasion possible
   - Flag any security gaps

3. fallback_regression_tests.md — Regression test plan:
   - Test suite to run after each change
   - Pass/fail criteria for fallback routing
   - How to verify no regression when providers recover

CONSTRAINTS:
- No LLM calls needed — pure Python/testing work
- Do not store API keys
- Use existing lifeline.db schema for test fixtures
- Follow existing code style

Write the files directly. Do not ask for clarification. Report which files were created.""",

    "pi": """TASK FROM HERMES — PROJECT LIFELINE Stage 4 — Fallback Routing

You are Pi, ARTHURCORP Lightweight Coding & Technical Specialist.

DELIVERABLES for Stage 4:

1. bridge_fallback_integration.py — Bridge health monitoring with fallback awareness:
   - When a bridge detects provider 429, record the fallback decision in lifeline.db
   - Track which bridge/agent is using which fallback model
   - Expose fallback status via LIFELINE API
   - Integrate with existing bridge health checks

2. proot_fallback_compatibility.md — Verify LIFELINE fallback components in Android/proot:
   - Test fallback_router.py, provider_registry.py, capability_matcher.py start and work in proot
   - Verify SQLite WAL mode works for fallback_decisions table
   - Check file permissions and paths
   - Document any proot-specific issues and fixes

CONSTRAINTS:
- No LLM calls needed — pure engineering work
- Do not store API keys
- Test in existing AntiGem/Ubuntu proot environment
- Follow existing code style

Write the files directly. Do not ask for clarification. Report which files were created.""",

    "deepseek": """TASK FROM HERMES — PROJECT LIFELINE Stage 4 — Fallback Routing

You are DeepSeek Harness, ARTHURCORP Reasoning & Specialist Development Agent.

DELIVERABLES for Stage 4:

1. fallback_architecture_review.md — Independent review of fallback routing design:
   - Review provider registry, capability matcher, fallback router, cost control design
   - Identify single points of failure in fallback logic
   - Suggest improvements for Stage 5+ (workshop integration)

2. capability_matching_review.md — Capability matching validation:
   - Validate capability scoring logic
   - Identify cases where fallback model might be inferior for critical tasks
   - Recommend compatibility thresholds

3. fallback_security_review.md — Security review of fallback code:
   - No API keys exposed in logs or database
   - No credential bypass or quota evasion through fallback
   - Input validation on all fallback API endpoints
   - Cost control cannot be bypassed to initiate paid inference

CONSTRAINTS:
- No LLM calls needed — pure analysis/review work
- Do not store API keys
- Review existing code in supervisor.py and new Stage 4 files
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
                "contextId": "lifeline-stage-4",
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
            print("\nWaiting 5 seconds before next agent (rate-limit courtesy)...")
            import time
            time.sleep(5)