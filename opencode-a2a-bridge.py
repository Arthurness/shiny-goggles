import json, os, base64, uuid, urllib.request, urllib.error, re
from http.server import BaseHTTPRequestHandler, HTTPServer

OC = "http://127.0.0.1:35175"
PORT = 4100
PASSWORD = open(os.path.expanduser(
    "~/ai-workspace/.opencode-server-password"
)).read()
WORKSPACE = os.path.expanduser("~/ai-workspace")
MEMORY_SERVICE_URL = "http://127.0.0.1:4105/api/v1"
PROJECT_ID = "project-zero"
NVIDIA_API_URL = "https://integrate.api.nvidia.com/v1/chat/completions"
NVIDIA_MODEL = "nvidia/nemotron-3-ultra-550b-a55b"

def get_nvidia_api_key():
    """Read NVIDIA API key from models.json."""
    models_json_paths = [
        "/data/data/ai.antigem/files/home/.pi/agent/models.json",
        os.path.expanduser("~/.pi/agent/models.json"),
        os.path.expanduser("~/ai-workspace/models.json"),
    ]
    for path in models_json_paths:
        try:
            with open(path, "r") as f:
                data = json.load(f)
                key = data.get("providers", {}).get("nvidia", {}).get("apiKey", "")
                if key:
                    return key
        except Exception:
            continue
    return os.environ.get("NVIDIA_API_KEY", "")

NVIDIA_API_KEY = get_nvidia_api_key()

auth = "Basic " + base64.b64encode(
    ("opencode:" + PASSWORD).encode()
).decode()

sessions = {}

MEMORY_FILE = os.path.join(WORKSPACE, "memory", "agent-opencode.md")
CENTRAL_MEMORY_FILE = os.path.join(WORKSPACE, "ARTHURCORP_TEAM_MEMORY.md")
PROJECT_MEMORY_FILE = os.path.join(WORKSPACE, "PROJECT_MEMORY.md")

MEMORY_UPDATE_PATTERN = re.compile(
    r"<<<MEMORY_UPDATE:agent-opencode>>>(.*?)<<<END_MEMORY_UPDATE>>>",
    re.DOTALL
)

# ─── LIFELINE resilience: provider error detection ──────────────────────────
class ProviderUnavailableError(Exception):
    """Raised when the inference provider returns 429/503/403."""
    def __init__(self, message, http_status=None, retry_after=None):
        super().__init__(message)
        self.http_status = http_status
        self.retry_after = retry_after


def provider_error_response(request_id, http_status, detail, retry_after=None):
    """Build a JSON-RPC error response (HTTP 200) for provider unavailability."""
    error = {
        "code": -32001,
        "message": f"Inference provider unavailable: {detail}",
        "data": {
            "provider_http_status": http_status,
            "provider": "nvidia",
            "inference_available": False,
            "retry_after_seconds": retry_after,
        }
    }
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "error": error
    }


def _ms_get(path, timeout=5):
    """GET from memory service, return None on failure."""
    try:
        req = urllib.request.Request(f"{MEMORY_SERVICE_URL}{path}")
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except Exception:
        return None


def _ms_create_record(record_type, title, content, agent_id, project_id, context_id=None, tags=None, source="agent_capture", confidence="confirmed", timeout=5):
    """Create a record in the memory service."""
    try:
        data = json.dumps({
            "record_type": record_type,
            "title": title,
            "content": content,
            "created_by": agent_id,
            "agent_id": agent_id,
            "project_id": project_id,
            "context_id": context_id,
            "tags": tags or [],
            "source": source,
            "confidence": confidence,
        }).encode()
        req = urllib.request.Request(
            f"{MEMORY_SERVICE_URL}/memory/records",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except Exception:
        return None


def load_memory_files():
    """Load central team memory, project memory, and OpenCode individual memory.
    Tries memory service first, falls back to local files."""
    memory_parts = []
    service_available = False

    # Try memory service first
    svc = _ms_get("/health")
    if svc is not None:
        service_available = True
        # Organization memory
        org_records = _ms_get("/memory/records?record_type=org_memory&status=active&page_size=10")
        if org_records:
            for rec in org_records.get("records", []):
                memory_parts.append(f"# {rec.get('title', 'Organization Memory')}\n{rec.get('content', '')}")

        # Project memory
        proj_records = _ms_get(f"/memory/records?record_type=project_memory&project_id={PROJECT_ID}&status=active&page_size=10")
        if proj_records:
            for rec in proj_records.get("records", []):
                memory_parts.append(f"# {rec.get('title', 'Project Memory')}\n{rec.get('content', '')}")

        # Agent memory
        agent_records = _ms_get(f"/memory/records?record_type=agent_memory&agent_id=opencode&status=active&page_size=10")
        if agent_records:
            for rec in agent_records.get("records", []):
                memory_parts.append(f"# {rec.get('title', 'Agent Memory')}\n{rec.get('content', '')}")

    # Fall back to local files if service unavailable or no records
    if not service_available or not memory_parts:
        memory_parts = []
        # Central team memory
        if os.path.exists(CENTRAL_MEMORY_FILE):
            with open(CENTRAL_MEMORY_FILE, "r") as f:
                memory_parts.append(f.read())

        # Project memory
        if os.path.exists(PROJECT_MEMORY_FILE):
            with open(PROJECT_MEMORY_FILE, "r") as f:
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
            # Also submit to memory service
            _ms_create_record(
                record_type="agent_memory",
                title=f"Agent memory update - {datetime_str()}",
                content=new_content,
                agent_id="opencode",
                project_id=PROJECT_ID,
                source="agent_capture",
                confidence="confirmed",
            )
            return "[Memory updated successfully]"
        except Exception as e:
            return f"[Memory update failed: {e}]"

    return MEMORY_UPDATE_PATTERN.sub(replace_update, text)


def datetime_str():
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()

def call_nvidia_directly(prompt: str) -> str:
    """Call NVIDIA API directly when OpenCode server can't authenticate."""
    if not NVIDIA_API_KEY:
        raise RuntimeError("NVIDIA_API_KEY not configured")
    data = json.dumps({
        "model": NVIDIA_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 4000,
        "temperature": 0.7,
    }).encode()
    req = urllib.request.Request(
        NVIDIA_API_URL,
        data=data,
        headers={
            "Authorization": f"Bearer {NVIDIA_API_KEY}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            result = json.loads(r.read().decode())
            choices = result.get("choices", [])
            if choices:
                return choices[0].get("message", {}).get("content", "")
            return ""
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")[:200]
        raise ProviderUnavailableError(
            f"NVIDIA direct HTTP {e.code}: {body}",
            http_status=e.code,
        )
    except Exception as e:
        raise ProviderUnavailableError(
            f"NVIDIA direct call failed: {e}",
            http_status=None,
        )

def oc(method, path, data=None):
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request(
        OC + "/api" + path, data=body, method=method,
        headers={"Authorization": auth,
                 "Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        # LIFELINE: detect provider rate-limit/outage
        code = e.code
        retry_after = None
        try:
            ra = e.headers.get("Retry-After")
            if ra:
                retry_after = int(ra)
        except Exception:
            pass
        body_text = ""
        try:
            body_text = e.read().decode(errors="replace")
        except Exception:
            pass
        if code in (429, 503, 403, 401):
            raise ProviderUnavailableError(
                f"Provider HTTP {code}: {body_text[:200]}",
                http_status=code,
                retry_after=retry_after,
            )
        raise
    except urllib.error.URLError as e:
        # LIFELINE: OpenCode server unreachable (connection refused, DNS failure, etc.)
        raise ProviderUnavailableError(
            f"OpenCode server unreachable: {str(e)}",
            http_status=None,
            retry_after=None,
        )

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
        except ProviderUnavailableError as e:
            # LIFELINE: If OpenCode server can't authenticate with NVIDIA (401),
            # or if OpenCode server is unreachable (connection refused),
            # fall back to direct NVIDIA API call
            if (e.http_status == 401 or e.http_status is None) and NVIDIA_API_KEY:
                try:
                    answer = call_nvidia_directly(prompt)
                    answer = extract_and_apply_memory_updates(answer)
                    return self.send_json({
                        "jsonrpc": "2.0",
                        "id": req.get("id") if "req" in locals() else None,
                        "result": {
                            "message": {
                                "messageId": str(uuid.uuid4()),
                                "contextId": context,
                                "role": "ROLE_AGENT",
                                "parts": [{"text": answer}]
                            }
                        }
                    })
                except ProviderUnavailableError as e2:
                    # Both OpenCode server and direct NVIDIA call failed
                    resp = provider_error_response(
                        req.get("id") if "req" in locals() else None,
                        e2.http_status,
                        str(e2),
                        retry_after=e2.retry_after,
                    )
                    return self.send_json(resp, 200)
            # LIFELINE: provider rate-limited/unavailable — return HTTP 200
            # so LIFELINE can distinguish "bridge up, inference down" from
            # "bridge down" (connection refused / HTTP 500).
            resp = provider_error_response(
                req.get("id") if "req" in locals() else None,
                e.http_status,
                str(e),
                retry_after=e.retry_after,
            )
            return self.send_json(resp, 200)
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
import socket

class ReuseAddrHTTPServer(HTTPServer):
    def server_bind(self):
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        super().server_bind()

server = ReuseAddrHTTPServer(("127.0.0.1", PORT), Handler)
server.serve_forever()
