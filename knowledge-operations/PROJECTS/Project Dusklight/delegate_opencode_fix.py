#!/usr/bin/env python3
import json
import urllib.request
import uuid

prompt = (
    "TASK FROM HERMES - PROJECT DUSKLIGHT - ADRENO GPU GEOMETRY LOADING FIX\n\n"
    "You are OpenCode, ARTHURCORP Primary Software Developer.\n\n"
    "TASK: Fix the Adreno GPU geometry loading issue in PROJECT DUSKLIGHT.\n\n"
    "PROJECT LOCATION: /root/ai-workspace/knowledge-operations/PROJECTS/Project Dusklight/extracted/dusklight-2.0.3/\n\n"
    "I have already fixed the WGSL shader storage texture formats (changed r32float/r32uint to rgba8unorm/rgba8uint in all 4 shader files). "
    "Now I need you to:\n"
    "1. Review the gfx.cpp WebGPU rendering service code for Adreno compatibility issues\n"
    "2. Add WebGPU uncaptured error callback to help diagnose rendering failures\n"
    "3. Add better surface format selection logic that prefers Adreno-compatible formats\n"
    "4. Add logging for pipeline creation and draw call failures\n"
    "5. Create a summary of all changes needed\n\n"
    "FILES TO MODIFY:\n"
    "- /root/ai-workspace/knowledge-operations/PROJECTS/Project Dusklight/extracted/dusklight-2.0.3/src/dusk/mods/svc/gfx.cpp\n\n"
    "KEY AREAS TO CHECK IN gfx.cpp:\n"
    "1. configure_present_target() - surface format selection\n"
    "2. draw_trampoline() - vertex buffer and draw call setup\n"
    "3. present_trampoline() - present target configuration\n"
    "4. gfx_get_device_info() - device info exposure\n"
    "5. Missing: WebGPU uncaptured error callback\n\n"
    "SPECIFIC CHANGES NEEDED:\n"
    "1. ADD UNCAPTURED ERROR CALLBACK:\n"
    "   After the WebGPU device is created (in aurora::gfx::device()), add:\n"
    "   device.SetUncapturedErrorCallback([](WGPUErrorType type, const char* message, void*) {\n"
    "       // Log the error\n"
    "   });\n"
    "2. IMPROVE SURFACE FORMAT SELECTION in configure_present_target():\n"
    "   - Add explicit preference for bgra8unorm (widely supported on Adreno)\n"
    "   - Log the selected format for debugging\n"
    "   - Add fallback chain that tries multiple formats\n"
    "3. ADD DRAW CALL ERROR HANDLING:\n"
    "   - Wrap draw calls in try/catch with detailed error logging\n"
    "   - Check if pipeline creation succeeded before drawing\n\n"
    "DELIVERABLE:\n"
    "1. Create /root/ai-workspace/knowledge-operations/PROJECTS/Project Dusklight/fixes/opencode_gfx_fixes.md with all changes made\n"
    "2. Apply the fixes to gfx.cpp\n"
    "3. Report what was changed and verify the file is still valid C++\n\n"
    "Write all changes directly. Do not ask for clarification."
)

payload = {
    "jsonrpc": "2.0",
    "id": str(uuid.uuid4()),
    "params": {
        "message": {
            "messageId": str(uuid.uuid4()),
            "contextId": "project-dusklight-opencode-fix",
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
        if 'error' in body:
            print(f'OpenCode: ERROR - {body["error"]}')
        else:
            text = body.get('result', {}).get('message', {}).get('parts', [{}])[0].get('text', 'NO TEXT')
            print(f'OpenCode: OK - {text[:500]}')
except Exception as e:
    print(f'OpenCode: FAILED - {e}')