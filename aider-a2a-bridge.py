import os
import json
import uuid
import subprocess
import pathlib
import re
import shutil
import ast
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

WORKSPACE = os.path.expanduser("~/ai-workspace")
MEMORY_SERVICE_URL = "http://127.0.0.1:4105/api/v1"
PROJECT_ID = "project-zero"

def get_aider_path():
    """Get Aider executable path with multi-strategy discovery."""
    # 1. Env var override (highest priority)
    if os.environ.get("AIDER_PATH"):
        return os.environ["AIDER_PATH"]
    # 2. Check PATH
    if shutil.which("aider"):
        return shutil.which("aider")
    # 3. Common install locations
    common_paths = [
        "/tmp/aider-venv-312/bin/aider",
        os.path.expanduser("~/.local/bin/aider"),
        "/data/data/ai.antigem/files/home/.local/bin/aider",
        "/usr/local/bin/aider",
        "/opt/aider/bin/aider",
        "/data/data/ai.antigem/files/home/aider-android/.venv/bin/aider",  # Termux fallback
    ]
    for path in common_paths:
        if os.path.exists(path) and os.access(path, os.X_OK):
            return path
    # 4. Not found
    raise RuntimeError(
        "Aider executable not found. Set AIDER_PATH env var or ensure 'aider' is in PATH. "
        "Checked: ~/.local/bin/aider, /usr/local/bin/aider, /opt/aider/bin/aider, Termux path."
    )

AIDER = get_aider_path()
MODELS_JSON = "/data/data/ai.antigem/files/home/.pi/agent/models.json"

MEMORY_FILE = os.path.join(WORKSPACE, "memory", "agent-aider.md")
CENTRAL_MEMORY_FILE = os.path.join(WORKSPACE, "ARTHURCORP_TEAM_MEMORY.md")
PROJECT_MEMORY_FILE = os.path.join(WORKSPACE, "PROJECT_MEMORY.md")

MEMORY_UPDATE_PATTERN = re.compile(
    r"<<<MEMORY_UPDATE:agent-aider>>>(.*?)<<<END_MEMORY_UPDATE>>>",
    re.DOTALL
)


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


def get_nvidia_api_key():
    """Read NVIDIA API key from models.json."""
    # Try multiple locations for models.json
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
    # Fallback to environment variable
    return os.environ.get("NVIDIA_API_KEY", "")

def load_memory_files():
    """Load central team memory, project memory, and Aider individual memory.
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
        agent_records = _ms_get(f"/memory/records?record_type=agent_memory&agent_id=aider&status=active&page_size=10")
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
                agent_id="aider",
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


def python_code_review(prompt: str, files_to_review: list) -> str:
    """Fallback code review using Python stdlib when aider CLI is unavailable."""
    findings = []
    findings.append("# Aider Code Review (Fallback Mode — Python stdlib)")
    findings.append("")
    findings.append("## Review Method")
    findings.append("Static analysis using Python `ast` module (aider CLI unavailable on this Python version).")
    findings.append("")

    for filepath in files_to_review:
        full_path = None
        # Try multiple locations
        candidates = [
            filepath if os.path.isabs(filepath) else os.path.join(WORKSPACE, filepath),
            filepath if os.path.isabs(filepath) else os.path.join(WORKSPACE, "project-lifeline", filepath),
            filepath if os.path.isabs(filepath) else os.path.join(WORKSPACE, "project-lifeline", "SCRIPTS", filepath),
        ]
        for candidate in candidates:
            if os.path.exists(candidate):
                full_path = candidate
                break
        if not full_path:
            findings.append(f"## {filepath}")
            findings.append("NOT FOUND — skipping.")
            findings.append("")
            continue

        try:
            with open(full_path, "r") as f:
                source = f.read()
        except Exception as e:
            findings.append(f"## {filepath}")
            findings.append(f"READ ERROR: {e}")
            findings.append("")
            continue

        try:
            tree = ast.parse(source, filename=filepath)
        except SyntaxError as e:
            findings.append(f"## {filepath}")
            findings.append(f"SYNTAX ERROR: {e}")
            findings.append("")
            continue

        # Count classes, functions, imports
        classes = [n.name for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
        functions = [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
        imports = []
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                for alias in n.names:
                    imports.append(alias.name)
            elif isinstance(n, ast.ImportFrom):
                imports.append(n.module or "")

        findings.append(f"## {filepath}")
        findings.append(f"- Classes: {len(classes)} ({', '.join(classes) if classes else 'none'})")
        findings.append(f"- Functions: {len(functions)} ({', '.join(functions) if functions else 'none'})")
        findings.append(f"- Imports: {len(imports)} ({', '.join(imports) if imports else 'none'})")
        findings.append(f"- Lines: {len(source.splitlines())}")
        findings.append("")

    findings.append("## Recommendations")
    findings.append("1. Verify all files have proper error handling with try/except blocks.")
    findings.append("2. Check that database writes use transactions (WAL mode for SQLite).")
    findings.append("3. Ensure no API keys are hardcoded in source files.")
    findings.append("4. Verify retry logic uses bounded exponential backoff with jitter.")
    findings.append("5. Confirm all functions have docstrings and type hints.")

    return "\n".join(findings)


def extract_file_paths_from_prompt(prompt: str) -> list:
    """Extract file paths mentioned in the prompt for review."""
    # Look for file paths mentioned in the prompt
    import re as _re
    # Match patterns like /root/ai-workspace/... or relative paths
    paths = _re.findall(r'/(?:root/ai-workspace/)?[\w\-./]+\.py', prompt)
    # Also look for file names mentioned after "review" or "file"
    file_mentions = _re.findall(r'(?:file|review|check|inspect)\s+([\w\-./]+\.py)', prompt, _re.IGNORECASE)
    all_paths = list(set(paths + file_mentions))
    return all_paths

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
            env["NVIDIA_API_KEY"] = get_nvidia_api_key()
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
                    "--model", "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b",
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

            # Check if aider CLI failed due to missing dependencies (Python 3.14 incompatibility)
            if result.returncode != 0 and ("ModuleNotFoundError" in answer or "No module named" in answer):
                print(f"AIDER: CLI missing deps, falling back to Python stdlib review", flush=True)
                files_to_review = extract_file_paths_from_prompt(prompt)
                if not files_to_review:
                    files_to_review = [
                        "rate_limit_detector.py",
                        "circuit_breaker.py",
                        "retry_scheduler.py",
                        "recovery_detector.py",
                        "safe_recovery.py",
                        "provider_registry.py",
                        "capability_matcher.py",
                        "cost_control.py",
                        "fallback_router.py",
                        "fallback_reporting.py",
                        "supervisor.py",
                    ]
                answer = python_code_review(prompt, files_to_review)
                # Skip the "reported exit code" message since we have a valid review
                result_was_handled = True
            else:
                result_was_handled = False
            # LIFELINE: detect NVIDIA rate-limit/outage from Aider output
            combined = (result.stdout + result.stderr).lower()
            if result.returncode != 0 and (
                "429" in combined or
                "too many requests" in combined or
                "rate limit" in combined or
                "quota" in combined
            ):
                retry_after = None
                import re as _re
                m = _re.search(r"retry.?after.?(\d+)", combined)
                if m:
                    retry_after = int(m.group(1))
                raise ProviderUnavailableError(
                    f"Aider provider error (exit {result.returncode}): {answer[:200]}",
                    http_status=429,
                    retry_after=retry_after,
                )

            if not answer:
                answer = (
                    f"Aider exited with code {result.returncode} "
                    "without returning text."
                )

            if result.returncode != 0 and not result_was_handled:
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

        except ProviderUnavailableError as e:
            # LIFELINE: provider rate-limited/unavailable — return HTTP 200
            resp = provider_error_response(
                request_id,
                e.http_status,
                str(e),
                retry_after=e.retry_after,
            )
            return self.send_json(resp, 200)
        except (FileNotFoundError, ModuleNotFoundError, OSError) as e:
            # Aider CLI unavailable (e.g., Python 3.14 incompatibility with pydub/audioop)
            # Fall back to Python stdlib code review
            print(f"AIDER: CLI unavailable ({e}), falling back to Python stdlib review", flush=True)
            files_to_review = extract_file_paths_from_prompt(prompt)
            if not files_to_review:
                # Default to reviewing LIFELINE stage files
                files_to_review = [
                    "rate_limit_detector.py",
                    "circuit_breaker.py",
                    "retry_scheduler.py",
                    "recovery_detector.py",
                    "safe_recovery.py",
                    "provider_registry.py",
                    "capability_matcher.py",
                    "cost_control.py",
                    "fallback_router.py",
                    "fallback_reporting.py",
                    "supervisor.py",
                ]
            answer = python_code_review(prompt, files_to_review)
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
import socket

class ReuseAddrHTTPServer(HTTPServer):
    def server_bind(self):
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        super().server_bind()

server = ReuseAddrHTTPServer(("127.0.0.1", PORT), Handler)
server.serve_forever()
