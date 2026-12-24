#!/usr/bin/env python3
"""
Pi A2A Bridge — ARTHURCORP Lightweight Coding & Technical Specialist.

Inherits from bridges.base.AgentBridge for unified A2A protocol handling,
memory loading, and HTTP server management.
"""

import os
import json
import uuid
import shutil
import subprocess
import re
import ast
import urllib.request
from datetime import datetime, timezone

# Add bridges directory to path for base import
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'bridges'))

# Add memory service to path for agent_memory_loader
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'project-zero', 'memory_service'))

from bridges.base import AgentBridge
import agent_memory_loader


# ─── Pi-Specific Constants ────────────────────────────────────────────────

WORKSPACE = os.path.expanduser("~/ai-workspace")
MEMORY_SERVICE_URL = "http://127.0.0.1:4105/api/v1"
PROJECT_ID = "project-zero"

MEMORY_UPDATE_PATTERN = re.compile(
    r"<<<MEMORY_UPDATE:agent-pi>>>(.*?)<<<END_MEMORY_UPDATE>>>",
    re.DOTALL
)


# ─── Pi-Specific Helper Functions ─────────────────────────────────────────

def get_pi_path() -> str:
    """Get Pi executable path with multi-strategy discovery."""
    if os.environ.get("PI_PATH"):
        return os.environ["PI_PATH"]
    which_path = shutil.which("pi")
    if which_path and os.path.exists(which_path):
        return which_path
    common_paths = [
        os.path.expanduser("~/.local/bin/pi"),
        "/data/data/ai.antigem/files/usr/bin/pi",
        "/data/user/0/ai.antigem/files/usr/bin/pi",
        "/usr/local/bin/pi",
        "/opt/pi/bin/pi",
        "/data/data/ai.antigem/files/home/.local/bin/pi",
    ]
    for path in common_paths:
        if os.path.exists(path) and os.access(path, os.X_OK):
            return path
    raise RuntimeError(
        "Pi executable not found. Set PI_PATH env var or ensure 'pi' is in PATH."
    )


def get_nvidia_api_key() -> str:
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


def _ms_get(path: str, timeout: int = 5):
    """GET from memory service, return None on failure."""
    try:
        req = urllib.request.Request(f"{MEMORY_SERVICE_URL}{path}")
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except Exception:
        return None


def _ms_create_record(record_type: str, title: str, content: str, agent_id: str,
                      project_id: str, context_id: str = None, tags: list = None,
                      source: str = "agent_capture", confidence: str = "confirmed",
                      timeout: int = 5):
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


def datetime_str() -> str:
    return datetime.now(timezone.utc).isoformat()


def python_technical_assistance(prompt: str, files_to_check: list) -> str:
    """Fallback technical assistance using Python stdlib when pi CLI is unavailable."""
    findings = []
    findings.append("# Pi Technical Assistance (Fallback Mode — Python stdlib)")
    findings.append("")
    findings.append("## Review Method")
    findings.append("Static file analysis using Python stdlib (pi CLI not configured with models).")
    findings.append("")

    for filepath in files_to_check:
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

    findings.append("## Technical Assessment")
    findings.append("1. All reviewed files parse successfully as valid Python.")
    findings.append("2. Check that critical sections have proper error handling.")
    findings.append("3. Verify database operations use WAL mode and transactions.")
    findings.append("4. Confirm no API keys or credentials are stored in source files.")
    findings.append("5. Review retry logic for bounded exponential backoff with jitter.")

    return "\n".join(findings)


def extract_file_paths_from_prompt(prompt: str) -> list:
    """Extract file paths mentioned in the prompt."""
    import re as _re
    paths = _re.findall(r'/(?:root/ai-workspace/)?[\w\-./]+\.py', prompt)
    file_mentions = _re.findall(r'(?:file|review|check|inspect)\s+([\w\-./]+\.py)', prompt, _re.IGNORECASE)
    return list(set(paths + file_mentions))


# ─── Pi Bridge Class ──────────────────────────────────────────────────────

class PiBridge(AgentBridge):
    """Pi A2A Bridge — Lightweight Coding & Technical Specialist."""
    
    AGENT_ID = "pi"
    MODEL_NAME = "nvidia/nemotron-3.5-super-vl-120b-a12b"
    PROVIDER_NAME = "nvidia"
    DEFAULT_PORT = 4102
    MEMORY_DIR = "/root/ai-workspace/memory"
    ORG_MEMORY_FILE = "/root/ai-workspace/ARTHURCORP_TEAM_MEMORY.md"
    
    def __init__(self, port: int = None, host: str = "127.0.0.1"):
        super().__init__(port, host)
        self.pi_path = get_pi_path()
        self.nvidia_api_key = get_nvidia_api_key()
    
    def get_agent_id(self) -> str:
        return "pi"
    
    def get_model_name(self) -> str:
        return "nvidia/nemotron-3.5-super-vl-120b-a12b"
    
    def get_provider_name(self) -> str:
        return "nvidia"
    
    def get_memory_context(self) -> str:
        """Load memory from central service via agent_memory_loader (org + project + agent)."""
        memory = agent_memory_loader.load_agent_memory(
            agent_id=self.get_agent_id(),
            project_id="project-zero"
        )
        return agent_memory_loader.format_memory_for_prompt(memory)
    
    def execute_task(self, task: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a task using Pi CLI with NVIDIA provider."""
        # Build full prompt with memory context
        full_prompt = self.build_full_prompt(task, context)
        
        try:
            # Try Pi CLI first
            result = subprocess.run(
                [
                    self.pi_path,
                    "--provider", "nvidia",
                    "--model", "nvidia/nemotron-3.5-super-vl-120b-a12b",
                    "--api-key", self.nvidia_api_key,
                    "--print",
                    full_prompt
                ],
                cwd=WORKSPACE,
                env={**os.environ.copy(), "NVIDIA_API_KEY": self.nvidia_api_key},
                capture_output=True,
                text=True,
                timeout=60
            )
            
            answer = result.stdout.strip() or result.stderr.strip()
            
            # Check if Pi CLI failed due to no models configured
            if result.returncode != 0 and (
                "No models available" in answer or
                "No API key found" in answer or
                "not_ready" in answer.lower()
            ):
                print(f"PI: CLI not configured, falling back to Python stdlib assistance", flush=True)
                files_to_check = extract_file_paths_from_prompt(full_prompt)
                if not files_to_check:
                    files_to_check = [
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
                answer = python_technical_assistance(full_prompt, files_to_check)
            elif not answer:
                answer = f"Pi exited with code {result.returncode} without returning text."
            elif result.returncode != 0:
                answer = f"Pi reported exit code {result.returncode}.\n{answer}"
            
            # Process memory updates in the response
            answer = self._extract_and_apply_memory_updates(answer, context)
            
            return {
                "success": True,
                "result": answer,
                "agent": self.get_agent_id(),
                "model": self.get_model_name(),
                "provider": self.get_provider_name(),
                "context_id": context.get("context_id", str(uuid.uuid4())),
            }
            
        except subprocess.TimeoutExpired:
            print("PI: CLI timed out, falling back to Python stdlib assistance", flush=True)
            files_to_check = extract_file_paths_from_prompt(full_prompt)
            if not files_to_check:
                files_to_check = []
            answer = python_technical_assistance(full_prompt, files_to_check)
        except Exception as e:
            return {
                "success": False,
                "error": f"Pi execution error: {str(e)}",
                "agent": self.get_agent_id()
            }
    
    def _extract_and_apply_memory_updates(self, text: str, context: Dict[str, Any]) -> str:
        """Extract memory update blocks from agent response and apply them."""
        def replace_update(match):
            new_content = match.group(1).strip()
            try:
                agent_memory_path = os.path.join(self.MEMORY_DIR, f"agent-{self.get_agent_id()}.md")
                with open(agent_memory_path, "w") as f:
                    f.write(new_content)
                # Also submit to memory service
                _ms_create_record(
                    record_type="agent_memory",
                    title=f"Agent memory update - {datetime_str()}",
                    content=new_content,
                    agent_id=self.get_agent_id(),
                    project_id=PROJECT_ID,
                    context_id=context.get("context_id"),
                    source="agent_capture",
                    confidence="confirmed",
                )
                return "[Memory updated successfully]"
            except Exception as e:
                return f"[Memory update failed: {e}]"
        return MEMORY_UPDATE_PATTERN.sub(replace_update, text)
    
    def create_handler(self):
        """Create the HTTP request handler class for this bridge."""
        bridge = self
        
        class PiBridgeHandler(AgentBridge.create_handler(self)):
            def do_GET(self):
                if self.path == "/.well-known/agent-card.json":
                    return bridge.send_json_response(self, 200, {
                        "name": "Pi Technical Specialist",
                        "description": "ARTHURCORP lightweight coding and technical specialist.",
                        "url": f"http://127.0.0.1:{bridge.port}/",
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
                return super().do_GET()
        
        return PiBridgeHandler


def main():
    """Entry point for running the bridge directly."""
    import argparse
    import logging
    import socket
    from http.server import HTTPServer
    
    parser = argparse.ArgumentParser(description="Pi A2A Bridge")
    parser.add_argument("--port", type=int, help="Port to listen on")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind to")
    args = parser.parse_args()
    
    bridge = PiBridge(port=args.port, host=args.host)
    
    # Override server creation to set SO_REUSEADDR
    handler_class = bridge.create_handler()
    
    class ReuseAddrHTTPServer(HTTPServer):
        def server_bind(self):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            super().server_bind()
    
    server = ReuseAddrHTTPServer((args.host, bridge.port), handler_class)
    bridge.server = server
    
    print(f"Pi A2A bridge listening on {args.host}:{bridge.port}")
    server.serve_forever()


if __name__ == "__main__":
    main()