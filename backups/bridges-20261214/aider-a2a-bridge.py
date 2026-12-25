import os
import json
import uuid
import subprocess
import pathlib
import re
from http.server import BaseHTTPRequestHandler, HTTPServer

WORKSPACE = os.path.expanduser("~/ai-workspace")
AIDER = "/data/data/ai.antigem/files/home/aider-android/.venv/bin/aider"
MODELS_JSON = "/data/data/ai.antigem/files/home/.pi/agent/models.json"

MEMORY_FILE = os.path.join(WORKSPACE, "memory", "agent-aider.md")
CENTRAL_MEMORY_FILE = os.path.join(WORKSPACE, "ARTHURCORP_TEAM_MEMORY.md")

MEMORY_UPDATE_PATTERN = re.compile(
    r"<<<MEMORY_UPDATE:agent-aider>>>(.*?)<<<END_MEMORY_UPDATE>>>",
    re.DOTALL
)

def get_nvidia_api_key():
    """Read NVIDIA API key from models.json."""
    try:
        with open(MODELS_JSON, "r") as f:
            data = json.load(f)
            return data.get("providers", {}).get("nvidia", {}).get("apiKey", "")
    except Exception:
        return ""

def load_memory_files():
    """Load central team memory and Aider individual memory."""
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

PORT = 4101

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
                "name": "Aider Coding Specialist",
                "description": "ARTHURCORP code editing, refactoring and Git specialist powered by Aider and NVIDIA Nemotron.",
                "url": f"http://127.0.0.1:{PORT}",
                "version": "1.0.0",
                "capabilities": {
                    "streaming": False,
                    "pushNotifications": False
                },
                "defaultInputModes": ["text"],
                "defaultOutputModes": ["text"],
                "skills": [{
                    "id": "code-editing",
                    "name": "Code editing and refactoring",
                    "description": "Modify, debug, refactor and review project code.",
                    "tags": ["coding", "refactoring", "git"]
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

            env = os.environ.copy()
            prefix = env.get(
                "PREFIX", "/data/user/0/ai.antigem/files/usr"
            )
            env["LD_LIBRARY_PATH"] = (
                prefix + "/lib" +
                (":" + env["LD_LIBRARY_PATH"]
                 if env.get("LD_LIBRARY_PATH") else "")
            )

            # Read NVIDIA API key directly from models.json
            nvidia_key = get_nvidia_api_key()
            env["OPENAI_API_KEY"] = nvidia_key
            env["OPENAI_API_BASE"] = "https://integrate.api.nvidia.com/v1"

            if not env["OPENAI_API_KEY"]:
                raise RuntimeError("NVIDIA_API_KEY is not available to Aider.")

            result = subprocess.run(
                [
                    AIDER,
                    "--model", "openai/nvidia/nemotron-3-ultra-550b-a55b",
                    "--openai-api-base", "https://integrate.api.nvidia.com/v1",
                    "--message", prompt,
                    "--yes-always",
                    "--no-pretty",
                    "--no-stream"
                ],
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
                answer = (
                    f"Aider exited with code {result.returncode} "
                    "without returning text."
                )

            if result.returncode != 0:
                answer = (
                    f"Aider reported exit code {result.returncode}.\n"
                    + answer
                )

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
            print("AIDER BRIDGE ERROR:", repr(e), flush=True)
            self.send_json({
                "jsonrpc": "2.0",
                "id": request_id,
                "error": {
                    "code": -32000,
                    "message": str(e)
                }
            }, 500)

    def log_message(self, format, *args):
        print("AIDER:", format % args, flush=True)

print(f"Aider A2A bridge listening on 127.0.0.1:{PORT}")
HTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
