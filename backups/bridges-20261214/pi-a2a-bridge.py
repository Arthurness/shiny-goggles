import os
import json
import uuid
import shutil
import subprocess
import re
from http.server import BaseHTTPRequestHandler, HTTPServer

PORT = 4102
WORKSPACE = os.path.expanduser("~/ai-workspace")
PI = shutil.which("pi")

MEMORY_FILE = os.path.join(WORKSPACE, "memory", "agent-pi.md")
CENTRAL_MEMORY_FILE = os.path.join(WORKSPACE, "ARTHURCORP_TEAM_MEMORY.md")

MEMORY_UPDATE_PATTERN = re.compile(
    r"<<<MEMORY_UPDATE:agent-pi>>>(.*?)<<<END_MEMORY_UPDATE>>>",
    re.DOTALL
)

def load_memory_files():
    """Load central team memory and Pi individual memory."""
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
                "name": "Pi Technical Specialist",
                "description": "ARTHURCORP lightweight coding and technical specialist.",
                "url": f"http://127.0.0.1:{PORT}",
                "version": "1.0.0",
                "capabilities": {
                    "streaming": False,
                    "pushNotifications": False
                },
                "defaultInputModes": ["text"],
                "defaultOutputModes": ["text"],
                "skills": [{
                    "id": "technical-coding",
                    "name": "Coding and technical assistance",
                    "description": "Coding, scripting, debugging and technical analysis.",
                    "tags": ["coding", "scripting", "technical"]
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
            prompt = "\n".join(
                part.get("text", "")
                for part in message.get("parts", [])
                if isinstance(part, dict)
            ).strip()

            if not prompt:
                raise ValueError("Empty task received")
            if not PI:
                raise RuntimeError("Pi executable was not found in PATH.")

            # Load and prepend memory files
            memory_content = load_memory_files()
            if memory_content:
                prompt = memory_content + "\n\n---\n\nTASK FROM HERMES:\n" + prompt
            else:
                prompt = "TASK FROM HERMES:\n" + prompt

            result = subprocess.run(
                [
                    PI,
                    "--provider", "nvidia",
                    "--model", "nvidia/nemotron-3-ultra-550b-a55b",
                    "--print",
                    prompt
                ],
                cwd=WORKSPACE,
                env=os.environ.copy(),
                capture_output=True,
                text=True,
                timeout=900
            )

            answer = result.stdout.strip() or result.stderr.strip()
            if not answer:
                answer = f"Pi exited with code {result.returncode} without returning text."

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
            print("PI BRIDGE ERROR:", repr(e), flush=True)
            self.send_json({
                "jsonrpc": "2.0",
                "id": request_id,
                "error": {"code": -32000, "message": str(e)}
            }, 500)

    def log_message(self, fmt, *args):
        print("PI:", fmt % args, flush=True)

print(f"Pi A2A bridge listening on 127.0.0.1:{PORT}")
HTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
