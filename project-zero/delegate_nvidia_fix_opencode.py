#!/usr/bin/env python3
import json
import urllib.request
import uuid

prompt = """TASK FROM HERMES — PROJECT ZERO INFRASTRUCTURE FIX

You are OpenCode, ARTHURCORP Primary Software Developer.

TASK: Fix NVIDIA inference for the OpenCode server so that A2A bridges can reach actual NVIDIA inference instead of returning fallback mode responses.

CURRENT STATE:
- OpenCode server is running on http://127.0.0.1:4096 (HTTP 200)
- NVIDIA API key is set: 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
- NVIDIA API directly returns HTTP 200 (verified)
- OpenCode config at /data/data/ai.antigem/files/home/.antigem_bridge/opencode/opencode.json has NVIDIA provider configured
- BUT: OpenCode server defaults to "deepseek-v4.1-flash-fast" model instead of NVIDIA model
- Bridges return fallback mode (static analysis) instead of actual NVIDIA inference

REQUIRED:
1. Investigate why OpenCode server isn't using the NVIDIA provider from opencode.json
2. Fix the OpenCode server configuration so it routes to NVIDIA model "nvidia/nemotron-3-ultra-550b-a55b"
3. Test that a prompt sent to OpenCode server gets an actual NVIDIA inference response (not fallback)
4. Verify all 4 A2A bridges can reach NVIDIA inference through OpenCode server

DELIVERABLE: Create /root/ai-workspace/project-zero/nvidia_inference_fix.md documenting:
- Root cause of the issue
- Fix applied
- Verification results (before/after)
- Any remaining issues

Do not ask for clarification. Report what was found and fixed."""

payload = {
    "jsonrpc": "2.0",
    "id": str(uuid.uuid4()),
    "params": {
        "message": {
            "messageId": str(uuid.uuid4()),
            "contextId": "project-zero-infrastructure-nvidia-fix",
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
