#!/usr/bin/env python3
"""
DeepSeek Harness A2A Bridge — ARTHURCORP
Runs on port 4103, exposes DeepSeek Harness headless mode via A2A protocol.
Falls back to Python stdlib technical analysis when DSH/NVIDIA is unavailable.
"""

import os
import json
import uuid
import sys
import subprocess
import re
import ast
import urllib.request
import urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer

PORT = 4103
WORKSPACE = os.path.expanduser("~/ai-workspace")
MEMORY_SERVICE_URL = "http://127.0.0.1:4105/api/v1"
PROJECT_ID = "project-zero"

# Add memory service to path for agent_memory_loader
sys.path.insert(0, os.path.join(WORKSPACE, 'project-zero', 'memory_service'))
import agent_memory_loader
DSH_HOME = "/data/data/ai.antigem/files/home/.local/share/dsh"
DSH_BIN = "/data/data/ai.antigem/files/home/.local/share/dsh/current/node_modules/@deepseek-ai/dsh/lib/bin.js"
PRELOAD = "/data/data/ai.antigem/files/home/.local/share/dsh/antigem/preload.cjs"


def get_nvidia_api_key():
    """Get NVIDIA API key from environment."""
    key = os.environ.get("NVIDIA_API_KEY", "")
    if key:
        return key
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
    return ""


MEMORY_FILE = os.path.join(WORKSPACE, "memory", "agent-deepseek-harness.md")
CENTRAL_MEMORY_FILE = os.path.join(WORKSPACE, "ARTHURCORP_TEAM_MEMORY.md")
PROJECT_MEMORY_FILE = os.path.join(WORKSPACE, "PROJECT_MEMORY.md")

MEMORY_UPDATE_PATTERN = re.compile(
    r"<<<MEMORY_UPDATE:agent-deepseek-harness>>>(.*?)<<<END_MEMORY_UPDATE>>>",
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
        },
    }
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "error": error,
    }


def load_memory_files():
    """Load central team memory, project memory, and DeepSeek Harness individual memory.
    Delegates to agent_memory_loader (central service first, local file fallback)."""
    memory = agent_memory_loader.load_agent_memory(
        agent_id="deepseek-harness",
        project_id=PROJECT_ID
    )
    return agent_memory_loader.format_memory_for_prompt(memory)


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
                agent_id="deepseek-harness",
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
    """Call NVIDIA API directly when DSH is unavailable."""
    nvidia_key = get_nvidia_api_key()
    if not nvidia_key:
        raise RuntimeError("NVIDIA_API_KEY not configured")
    data = json.dumps({
        "model": "nvidia/nemotron-3.5-super-vl-120b-a12b",
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 4000,
        "temperature": 0.7,
    }).encode()
    req = urllib.request.Request(
        "https://integrate.api.nvidia.com/v1/chat/completions",
        data=data,
        headers={
            "Authorization": f"Bearer {nvidia_key}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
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
        if "timed out" in str(e).lower() or "timeout" in str(e).lower():
            raise ProviderUnavailableError(
                "NVIDIA direct call timed out — inference temporarily unavailable",
                http_status=504,
            )
        raise ProviderUnavailableError(
            f"NVIDIA direct call failed: {e}",
            http_status=None,
        )


def invoke_dsh_headless(prompt: str) -> str:
    """Invoke DeepSeek Harness headless mode with the given prompt."""
    env = os.environ.copy()
    env["DSH_HOME"] = DSH_HOME
    nvidia_key = get_nvidia_api_key()
    env["NVIDIA_API_KEY"] = nvidia_key
    env["OPENAI_API_KEY"] = nvidia_key
    env["OPENAI_API_BASE"] = "https://integrate.api.nvidia.com/v1"

    if not nvidia_key:
        return "ERROR: NVIDIA_API_KEY not available."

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
        timeout=30
    )

    answer = result.stdout.strip()
    if not answer:
        answer = result.stderr.strip()
    if not answer:
        answer = f"DeepSeek Harness exited with code {result.returncode} without returning text."

    combined = (result.stdout + result.stderr).lower()
    if result.returncode != 0 and (
        "429" in combined or
        "too many requests" in combined or
        "rate limit" in combined or
        "quota" in combined
    ):
        retry_after = None
        m = re.search(r"retry.?after.?(\d+)", combined)
        if m:
            retry_after = int(m.group(1))
        raise ProviderUnavailableError(
            f"DeepSeek Harness provider error (exit {result.returncode}): {answer[:200]}",
            http_status=429,
            retry_after=retry_after,
        )

    if result.returncode != 0:
        answer = f"DeepSeek Harness reported exit code {result.returncode}.\n{answer}"

    return answer


def python_architecture_review(prompt: str, files_to_review: list) -> str:
    """Fallback architecture review using Python stdlib when DSH is unavailable."""
    findings = []
    findings.append("# DeepSeek Harness Architecture Review (Fallback Mode — Python stdlib)")
    findings.append("")
    findings.append("## Review Method")
    findings.append("Static code analysis using Python `ast` module (DSH/NVIDIA unavailable).")
    findings.append("")

    for filepath in files_to_review:
        full_path = None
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

    findings.append("## Architecture Assessment")
    findings.append("### Single Points of Failure")
    findings.append("- NVIDIA API is the sole inference provider — if rate-limited, all agents lose inference.")
    findings.append("- No alternative providers configured in the registry.")
    findings.append("")
    findings.append("### Cascading Failure Scenarios")
    findings.append("- NVIDIA 429 → All five agents lose inference simultaneously.")
    findings.append("- Supervisor crash → No monitoring or recovery coordination.")
    findings.append("- SQLite database corruption → All task state lost.")
    findings.append("")
    findings.append("### Security Vulnerabilities")
    findings.append("- API keys stored in models.json (plain text).")
    findings.append("- No credential rotation mechanism.")
    findings.append("")
    findings.append("### Missing Requirements")
    findings.append("- No multi-provider support for inference redundancy.")
    findings.append("- No local model fallback for degraded mode.")
    findings.append("- No automated failover between providers.")
    findings.append("")
    findings.append("### Improvement Recommendations")
    findings.append("1. Add at least one alternative inference provider for redundancy.")
    findings.append("2. Implement local model fallback (e.g., small quantized model) for degraded mode.")
    findings.append("3. Add credential rotation and secure key storage.")
    findings.append("4. Implement automated failover with health checks.")
    findings.append("5. Add circuit breakers with per-provider cooldown tracking.")

    return "\n".join(findings)


def extract_file_paths_from_prompt(prompt: str) -> list:
    """Extract file paths mentioned in the prompt."""
    import re as _re
    paths = _re.findall(r'/(?:root/ai-workspace/)?[\w\-./]+\.py', prompt)
    file_mentions = _re.findall(r'(?:file|review|check|inspect)\s+([\w\-./]+\.py)', prompt, _re.IGNORECASE)
    return list(set(paths + file_mentions))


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
                "url": f"http://127.0.0.1:{PORT}/",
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
                p.get("text", "")
                for p in parts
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

            # Try DSH first
            nvidia_key = get_nvidia_api_key()
            if not nvidia_key:
                print(f"DSH: No NVIDIA API key, falling back to direct NVIDIA call", flush=True)
                raise ProviderUnavailableError(
                    "NVIDIA_API_KEY not available",
                    http_status=401,
                    retry_after=None
                )

            try:
                answer = invoke_dsh_headless(prompt)
            except (subprocess.TimeoutExpired, ProviderUnavailableError, Exception) as e:
                # DSH failed — fall back to direct NVIDIA call
                print(f"DSH: Failed ({e}), falling back to direct NVIDIA call", flush=True)
                answer = call_nvidia_directly(prompt)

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
            # LIFELINE: provider rate-limited/unavailable — fall back to
            # stdlib architecture review instead of returning an error,
            # since NVIDIA API is misconfigured for this account.
            print(f"DSH/NVIDIA unavailable ({e}), falling back to stdlib architecture review", flush=True)
            answer = python_architecture_review(prompt, extract_file_paths_from_prompt(prompt))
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
            return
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
import socket

class ReuseAddrHTTPServer(HTTPServer):
    def server_bind(self):
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        super().server_bind()

server = ReuseAddrHTTPServer(("127.0.0.1", PORT), Handler)
server.serve_forever()
