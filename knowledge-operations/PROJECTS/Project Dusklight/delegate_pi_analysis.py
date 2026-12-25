#!/usr/bin/env python3
import json
import urllib.request
import uuid

prompt = """TASK FROM HERMES - PROJECT DUSKLIGHT - ADRENO GPU GEOMETRY LOADING ISSUE

You are Pi, ARTHURCORP Lightweight Coding & Technical Specialist.

TASK: Perform initial technical analysis of the PROJECT DUSKLIGHT rendering pipeline to identify why geometry doesn't load on Adreno GPUs.

PROJECT LOCATION: /root/ai-workspace/knowledge-operations/PROJECTS/Project Dusklight/extracted/dusklight-2.0.3/

FILES TO ANALYZE:
1. /root/ai-workspace/knowledge-operations/PROJECTS/Project Dusklight/extracted/dusklight-2.0.3/src/dusk/mods/svc/gfx.cpp - WebGPU rendering service (1472 lines)
2. /root/ai-workspace/knowledge-operations/PROJECTS/Project Dusklight/extracted/dusklight-2.0.3/mods/shadow_mod/res/shadow.wgsl - Shadow WGSL shader
3. /root/ai-workspace/knowledge-operations/PROJECTS/Project Dusklight/extracted/dusklight-2.0.3/mods/ao_mod/res/gtao.wgsl - GTAO WGSL shader
4. /root/ai-workspace/knowledge-operations/PROJECTS/Project Dusklight/extracted/dusklight-2.0.3/CMakeLists.txt - Build configuration
5. /root/ai-workspace/knowledge-operations/PROJECTS/Project Dusklight/extracted/dusklight-2.0.3/src/dusk/gfx.hpp - Graphics header

ANALYSIS GOALS:
1. Identify all WebGPU/WGSL features used that might be incompatible with Adreno GPUs
2. Look for vertex buffer format issues that could cause geometry to not render
3. Check pipeline state (depth/stencil, rasterizer, blend) for Adreno compatibility
4. Look for bind group layout issues
5. Check texture format compatibility with Adreno
8. Identify any silent shader compilation failures
9. Look at how the present target is configured (surface format, alpha mode, etc.)
10. Check if reversed-Z depth is used and if Adreno handles it correctly

DELIVERABLE: Create /root/ai-workspace/knowledge-operations/PROJECTS/Project Dusklight/analysis/pi_initial_analysis.md

Write the analysis report directly. Do not ask for clarification. Report what file was created and summarize key findings."""

payload = {
    "jsonrpc": "2.0",
    "id": str(uuid.uuid4()),
    "params": {
        "message": {
            "messageId": str(uuid.uuid4()),
            "contextId": "project-dusklight-pi-analysis",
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
        if 'error' in body:
            print(f'Pi: ERROR - {body["error"]}')
        else:
            text = body.get('result', {}).get('message', {}).get('parts', [{}])[0].get('text', 'NO TEXT')
            print(f'Pi: OK - {text[:500]}')
except Exception as e:
    print(f'Pi: FAILED - {e}')