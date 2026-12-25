#!/usr/bin/env python3
"""
DeepSeek Harness A2A Bridge — ARTHURCORP
Runs on port 4103, exposes DeepSeek Harness headless mode via A2A protocol.
"""

import os
import json
import uuid
import subprocess
import re
from http.server import BaseHTTPRequestHandler, HTTPServer

PORT = 4103
WORKSPACE = os.path.expanduser("~/ai-workspace")
DSH_HOME = "/data/data/ai.antigem/files/home/.local/share/dsh"
DSH_BIN = "/data/data/ai.antigem/files/home/.local/share/dsh/current/node_modules/@deepseek-ai/dsh/lib/bin.js"
PRELOAD = "/data/data/ai.antigem/files/home/.local/share/dsh/antigem/preload.cjs"
NVIDIA_API_KEY = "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"

MEMORY_FILE = os.path.join(WORKSPACE, "memory", "agent-deepseek-harness.md")
CENTRAL_MEMORY_FILE = os.path.join(WORKSPACE, "ARTHURCORP_TEAM_MEMORY.md")

MEMORY_UPDATE_PATTERN = re.compile(
    r"<<<MEMORY_UPDATE:agent-deepseek-harness>>>(.*?)<<<END_MEMORY_UPDATE>>>",
    re.DOTALL
)

def load_memory_files():
    """Load central team memory and DeepSeek Harness individual memory."""
    memory_parts = []

    # Central team memory
    if os.path.exists(CENTRAL_MEMORY_FILE):
        with open(CENTRAL_MEMORY_FILE, "r") as f:
            memory_parts.append(f.read())

    # Individual agent memory
    if os.path.exists(MEMORY_FILE):
        with open(MEMORY_FILE, "r") as f:
            memory_parts.append(f.read())

    return "\n\n---\n\n".join(memory_parts) if memory_parts else ""

def extract_and_apply_memory_updates(text: str) -> str:
    """Extract memory update blocks from agent response and apply them."""
    def replace_update(match):
        new_content = match.group(1).strip()
        try:
            with open(MEMORY_FILE, "w") as f:
                f.write(new_content)
            return "[Memory updated successfully]"
        except Exception as e:
            return f"[Memory update failed: {e}]"

    return MEMORY_UPDATE_PATTERN.sub(replace_update, text)

def invoke_dsh_headless(prompt: str) -> str:
    """Invoke DeepSeek Harness headless mode with the given prompt."""
    env = os.environ.copy()
    env["DSH_HOME"] = DSH_HOME
    env["NVIDIA_API_KEY"] = NVIDIA_API_KEY
    env["OPENAI_API_KEY"] = NVIDIA_API_KEY
    env["OPENAI_API_BASE"] = "https://integrate.api.nvidia.com/v1"

    cmd = [
        "node",
        "--expose-internals",
        "--require", PRELOAD,
        DSH_BIN,
        "--profile", "headless",
        prompt
    ]

    result = subprocess.run(
        cmd,
        cwd=WORKSPACE,
        env=env,
        capture_output=True,
        text=True,
        timeout=900
    )

    answer = result.stdout.strip()
    if not answer:
        answer = result.stderr.strip()
    if not answer:
        answer = f"DeepSeek Harness exited with code {result.returncode} without returning text."

    if result.returncode != 0:
        answer = f"DeepSeek Harness reported exit code {result.returncode}.\n{answer}"

    return answer

class Handler(BaseHTTPRequestHandler):
    def send_json(self, obj, status=200):
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/.well-known/agent-card.json":
            return self.send_json({
                "name": "DeepSeek Harness",
                "description": "ARTHURCORP Reasoning & Specialist Development Agent powered by DeepSeek Harness.",
                "url": f"http://127.0.0.1:{PORT}",
                "version": "1.0.0",
                "capabilities": {
                    "streaming": False,
                    "pushNotifications": False
                },
                "defaultInputModes": ["text"],
                "defaultOutputModes": ["text"],
                "skills": [{
                    "id": "reasoning-specialist-development",
                    "name": "Reasoning & Specialist Development",
                    "description": "Extended reasoning, architectural planning, complex decomposition, specialist analysis.",
                    "tags": ["reasoning", "planning", "analysis", "architecture"]
                }]
            })
        self.send_json({"error": "Not found"}, 404)

    def do_POST(self):
        request_id = None
        try:
            req = json.loads(self.rfile.read(
                int(self.headers.get("Content-Length", 0))
            ))
            request_id = req.get("id")
            message = req.get("params", {}).get("message", {})
            parts = message.get("parts", [])
            prompt = "\n".join(
                p.get("text", "") for p in parts
                if isinstance(p, dict)
            ).strip()

            if not prompt:
                raise ValueError("Empty task received")

            # Load and prepend memory files
            memory_content = load_memory_files()
            if memory_content:
                prompt = memory_content + "\n\n---\n\nTASK FROM HERMES:\n" + prompt
            else:
                prompt = "TASK FROM HERMES:\n" + prompt

            # Invoke DeepSeek Harness headless
            answer = invoke_dsh_headless(prompt)

            # Process memory updates in the response
            answer = extract_and_apply_memory_updates(answer)

            context = message.get("contextId") or str(uuid.uuid4())

            self.send_json({
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {
                    "message": {
                        "messageId": str(uuid.uuid4()),
                        "contextId": context,
                        "role": "ROLE_AGENT",
                        "parts": [{"text": answer}]
                    }
                }
            })

        except Exception as e:
            print("DEEPSEEK HARNESS BRIDGE ERROR:", repr(e), flush=True)
            self.send_json({
                "jsonrpc": "2.0",
                "id": request_id,
                "error": {"code": -32000, "message": str(e)}
            }, 500)

    def log_message(self, format, *args):
        print("DEEPSEEK:", format % args, flush=True)

print(f"DeepSeek Harness A2A bridge listening on 127.0.0.1:{PORT}")
HTTPServer(("127.0.0.1", PORT), Handler).serve_forever()