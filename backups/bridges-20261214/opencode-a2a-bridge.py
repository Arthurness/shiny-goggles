import json, os, base64, uuid, urllib.request, re
from http.server import BaseHTTPRequestHandler, HTTPServer

OC = "http://127.0.0.1:4096"
PORT = 4100
PASSWORD = open(os.path.expanduser(
    "~/ai-workspace/.opencode-server-password"
)).read()
WORKSPACE = os.path.expanduser("~/ai-workspace")

auth = "Basic " + base64.b64encode(
    ("opencode:" + PASSWORD).encode()
).decode()

sessions = {}

MEMORY_FILE = os.path.join(WORKSPACE, "memory", "agent-opencode.md")
CENTRAL_MEMORY_FILE = os.path.join(WORKSPACE, "ARTHURCORP_TEAM_MEMORY.md")

MEMORY_UPDATE_PATTERN = re.compile(
    r"<<<MEMORY_UPDATE:agent-opencode>>>(.*?)<<<END_MEMORY_UPDATE>>>",
    re.DOTALL
)

def load_memory_files():
    """Load central team memory and OpenCode individual memory."""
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

def oc(method, path, data=None):
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request(
        OC + "/api" + path, data=body, method=method,
        headers={"Authorization": auth,
                 "Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=600) as r:
        raw = r.read()
        return json.loads(raw) if raw else {}

class Handler(BaseHTTPRequestHandler):
    def send_json(self, obj, status=200):
        data = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/.well-known/agent-card.json":
            return self.send_json({
                "name": "OpenCode Developer",
                "description": "Coding specialist powered by OpenCode.",
                "url": f"http://127.0.0.1:{PORT}/",
                "version": "1.0.0",
                "supportedInterfaces": [{
                    "url": f"http://127.0.0.1:{PORT}/",
                    "protocolBinding": "JSONRPC",
                    "protocolVersion": "1.0"
                }],
                "capabilities": {
                    "streaming": False,
                    "pushNotifications": False
                },
                "defaultInputModes": ["text/plain"],
                "defaultOutputModes": ["text/plain"],
                "skills": [{
                    "id": "software-development",
                    "name": "Software development",
                    "description": "Implement, debug and modify code."
                }]
            })
        self.send_json({"error": "Not found"}, 404)

    def do_POST(self):
        try:
            req = json.loads(self.rfile.read(
                int(self.headers.get("Content-Length", 0))
            ))
            msg = req.get("params", {}).get("message", {})
            context = msg.get("contextId") or str(uuid.uuid4())
            prompt = "\n".join(
                p.get("text", "") for p in msg.get("parts", [])
                if isinstance(p, dict)
            )
            if not prompt.strip():
                raise ValueError("Empty task")

            # Load and prepend memory files
            memory_content = load_memory_files()
            if memory_content:
                prompt = memory_content + "\n\n---\n\nTASK FROM HERMES:\n" + prompt
            else:
                prompt = "TASK FROM HERMES:\n" + prompt

            sid = sessions.get(context)
            if not sid:
                session = oc("POST", "/session", {"title": "Hermes delegated task"})
                sid = (
                    session.get("id")
                    or session.get("sessionID")
                    or session.get("session", {}).get("id")
                    or session.get("data", {}).get("id")
                    if isinstance(session, dict) else None
                )
                if not sid:
                    raise RuntimeError(
                        "Unexpected OpenCode session response: "
                        + repr(session)
                    )
                sessions[context] = sid

            oc("POST", f"/session/{sid}/prompt", {
                "text": prompt
            })

            # Wait for OpenCode to finish generating.
            oc("POST", f"/experimental/session/{sid}/wait")

            # Retrieve the newest messages from the session.
            messages = oc(
                "GET",
                f"/session/{sid}/message?limit=20&order=desc"
            )

            items = messages.get("data", []) if isinstance(messages, dict) else messages

            answer = ""
            if isinstance(items, list):
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    if item.get("type") != "assistant":
                        continue

                    content = item.get("content", [])
                    if isinstance(content, list):
                        answer = "\\n".join(
                            part.get("text", "")
                            for part in content
                            if isinstance(part, dict)
                            and part.get("type") == "text"
                        )

                    if answer.strip():
                        break

            if not answer.strip():
                raise RuntimeError(
                    "OpenCode finished but returned no assistant text."
                )

            # Process memory updates in the response
            answer = extract_and_apply_memory_updates(answer)

            return self.send_json({
                "jsonrpc": "2.0",
                "id": req.get("id"),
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
            print("BRIDGE ERROR:", repr(e), "URL:", getattr(e, "url", "unknown"), "BODY:", e.read().decode(errors="replace") if hasattr(e, "read") else "", flush=True)
            return self.send_json({
                "jsonrpc": "2.0",
                "id": req.get("id") if "req" in locals() else None,
                "error": {"code": -32000, "message": str(e)}
            }, 500)

    def log_message(self, *args):
        pass

print(f"OpenCode A2A bridge listening on 127.0.0.1:{PORT}")
HTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
