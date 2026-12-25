#!/usr/bin/env python3
"""
Cline A2A Bridge — ARTHURCORP Software Development Agent Bridge

Exposes Cline (AI coding assistant) as an A2A agent on port 4106.
Inherits from bridges.base.AgentBridge for unified infrastructure.
"""

import os
import json
import uuid
import subprocess
import re
import shutil
import ast
import urllib.request
import urllib.error
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional

import sys
# Add workspace root to path for bridge imports
sys.path.insert(0, "/root/ai-workspace")

# Add memory service to path for agent_memory_loader
sys.path.insert(0, "/root/ai-workspace/project-zero/memory_service")

from bridges.base import AgentBridge
import agent_memory_loader

WORKSPACE = os.path.expanduser("~/ai-workspace")
MEMORY_SERVICE_URL = "http://127.0.0.1:4105/api/v1"
PROJECT_ID = "project-zero"
DEFAULT_PORT = 4106

MEMORY_FILE = os.path.join(WORKSPACE, "memory", "agent-cline.md")

MEMORY_UPDATE_PATTERN = re.compile(
    r"<<<MEMORY_UPDATE:agent-cline>>>(.*?)<<<END_MEMORY_UPDATE>>>",
    re.DOTALL
)

# ─── LIFELINE resilience: provider error detection ──────────────────────────
class ProviderUnavailableError(Exception):
    """Raised when the inference provider returns 429/503/403/401."""
    def __init__(self, message, http_status=None, retry_after=None):
        super().__init__(message)
        self.http_status = http_status
        self.retry_after = retry_after


def get_cline_path() -> Optional[str]:
    """Get Cline executable path with multi-strategy discovery."""
    # 1. Env var override (highest priority)
    if os.environ.get("CLINE_PATH"):
        return os.environ["CLINE_PATH"]
    # 2. Check PATH
    if shutil.which("cline"):
        return shutil.which("cline")
    # 3. Common install locations
    common_paths = [
        os.path.expanduser("~/.local/bin/cline"),
        "/data/data/ai.antigem/files/home/.local/bin/cline",
        "/usr/local/bin/cline",
        "/opt/cline/bin/cline",
        os.path.expanduser("~/.config/cline/cline"),
    ]
    for path in common_paths:
        if os.path.exists(path) and os.access(path, os.X_OK):
            return path
    # 4. Not found — will fall back to static analysis
    return None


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
    # Fallback to environment variable
    return os.environ.get("NVIDIA_API_KEY", "")


def call_nvidia_directly(prompt: str) -> str:
    """Call NVIDIA API directly when needed."""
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


def cline_code_review(prompt: str, files_to_review: List[str]) -> str:
    """Fallback code review using Python stdlib when Cline CLI is unavailable."""
    findings = []
    findings.append("# Cline Code Review (Fallback Mode — Python stdlib)")
    findings.append("")
    findings.append("## Review Method")
    findings.append("Static analysis using Python `ast` module (Cline CLI unavailable).")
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

    findings.append("## Recommendations")
    findings.append("1. Verify all files have proper error handling with try/except blocks.")
    findings.append("2. Check that database writes use transactions (WAL mode for SQLite).")
    findings.append("3. Ensure no API keys are hardcoded in source files.")
    findings.append("4. Verify retry logic uses bounded exponential backoff with jitter.")
    findings.append("5. Confirm all functions have docstrings and type hints.")

    return "\n".join(findings)


def extract_file_paths_from_prompt(prompt: str) -> List[str]:
    """Extract file paths mentioned in the prompt for review."""
    paths = re.findall(r'/(?:root/ai-workspace/)?[\w\-./]+\.py', prompt)
    file_mentions = re.findall(r'(?:file|review|check|inspect)\s+([\w\-./]+\.py)', prompt, re.IGNORECASE)
    all_paths = list(set(paths + file_mentions))
    return all_paths

class ClineBridge(AgentBridge):
    """Cline A2A Bridge implementation."""

    AGENT_ID = "cline"
    MODEL_NAME = "nvidia/nemotron-3.5-super-vl-120b-a12b"
    PROVIDER_NAME = "nvidia"
    DEFAULT_PORT = 4106

    def __init__(self, port: Optional[int] = None, host: str = "127.0.0.1"):
        super().__init__(port=port, host=host)
        self.cline_path = get_cline_path()

    def get_agent_id(self) -> str:
        return "cline"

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

    def create_handler(self):
        """Create the HTTP request handler class for this bridge."""
        bridge = self

        class ClineBridgeHandler(AgentBridge.create_handler(self)):
            def do_GET(self):
                if self.path == "/.well-known/agent-card.json":
                    return bridge.send_json_response(self, 200, {
                        "name": "Cline Development Agent",
                        "description": "ARTHURCORP autonomous development agent.",
                        "url": f"http://127.0.0.1:{bridge.port}/",
                        "version": "1.0.0",
                        "capabilities": {
                            "streaming": False,
                            "pushNotifications": False
                        },
                        "defaultInputModes": ["text"],
                        "defaultOutputModes": ["text"],
                        "skills": [{
                            "id": "software-development",
                            "name": "Software development",
                            "description": "Autonomous coding, task execution and code analysis.",
                            "tags": ["coding", "development", "analysis"]
                        }]
                    })
                return super().do_GET()

        return ClineBridgeHandler

    def execute_task(self, task: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a task using Cline CLI with NVIDIA flags, with fallbacks."""
        try:
            # Build full prompt with memory context
            full_prompt = self.build_full_prompt(task, context)

            # Try Cline CLI first
            if self.cline_path:
                env = os.environ.copy()
                api_key = get_nvidia_api_key()
                env["NVIDIA_API_KEY"] = api_key
                env["OPENAI_API_KEY"] = api_key
                env["OPENAI_API_BASE"] = "https://integrate.api.nvidia.com/v1"

                try:
                    result = subprocess.run(
                        [
                            self.cline_path,
                            "-P", "nvidia",
                            "-k", api_key,
                            "-m", "nvidia/nemotron-3.5-super-vl-120b-a12b",
                            full_prompt,
                        ],
                        cwd=WORKSPACE,
                        env=env,
                        capture_output=True,
                        text=True,
                        timeout=30  # 30s timeout - CLI must respond quickly or fall back
                    )
                except subprocess.TimeoutExpired:
                    print(f"CLINE: CLI timed out - using direct NVIDIA inference", flush=True)
                    answer = call_nvidia_directly(full_prompt)
                    answer = extract_and_apply_memory_updates(answer)
                    return {
                        "success": True,
                        "result": answer,
                        "agent": self.get_agent_id(),
                        "model": self.get_model_name(),
                        "provider": self.get_provider_name(),
                        "fallback": "cline-cli-timeout",
                    }

                answer = result.stdout.strip()
                if not answer:
                    answer = result.stderr.strip()

                # If Cline failed due to missing deps, fall back to stdlib review
                if result.returncode != 0 and ("ModuleNotFoundError" in answer or "No module named" in answer):
                    print(f"CLINE: CLI missing deps, falling back to Python stdlib review", flush=True)
                    files_to_review = extract_file_paths_from_prompt(full_prompt)
                    if not files_to_review:
                        files_to_review = [
                            "opencode-a2a-bridge.py",
                            "aider-a2a-bridge.py",
                            "pi-a2a-bridge.py",
                            "deepseek-a2a-bridge.py",
                        ]
                    answer = cline_code_review(full_prompt, files_to_review)

                # Check for NVIDIA rate-limit/outage
                combined = (result.stdout + result.stderr).lower()
                if result.returncode != 0 and (
                    "429" in combined or
                    "too many requests" in combined or
                    "rate limit" in combined or
                    "quota" in combined
                ):
                    import re as _re
                    m = _re.search(r"retry.?after.?(\d+)", combined)
                    retry_after = int(m.group(1)) if m else None
                    raise ProviderUnavailableError(
                        f"Cline provider error (exit {result.returncode}): {answer[:200]}",
                        http_status=429,
                        retry_after=retry_after,
                    )

                if not answer:
                    answer = f"Cline exited with code {result.returncode} without returning text."

                if result.returncode != 0:
                    answer = (
                        f"Cline reported exit code {result.returncode}.\n"
                        + answer
                    )

            else:
                # Cline CLI not available — use direct NVIDIA inference
                print(f"CLINE: CLI not found, using direct NVIDIA inference", flush=True)
                answer = call_nvidia_directly(full_prompt)

            # Process memory updates in the response
            answer = extract_and_apply_memory_updates(answer)

            return {
                "success": True,
                "result": answer,
                "agent": self.get_agent_id(),
                "model": self.get_model_name(),
                "provider": self.get_provider_name(),
            }

        except ProviderUnavailableError as e:
            # LIFELINE: provider rate-limited/unavailable — return error with provider data
            return {
                "success": False,
                "error": f"Inference provider unavailable: {e}",
                "agent": self.get_agent_id(),
                "provider_error": True,
                "http_status": e.http_status,
                "retry_after": e.retry_after,
            }
        except (FileNotFoundError, ModuleNotFoundError, OSError) as e:
            # Cline CLI unavailable — fall back to Python stdlib review
            print(f"CLINE: CLI unavailable ({e}), falling back to Python stdlib review", flush=True)
            files_to_review = extract_file_paths_from_prompt(task)
            if not files_to_review:
                files_to_review = [
                    "opencode-a2a-bridge.py",
                    "aider-a2a-bridge.py",
                    "pi-a2a-bridge.py",
                    "deepseek-a2a-bridge.py",
                ]
            answer = cline_code_review(task, files_to_review)
            answer = extract_and_apply_memory_updates(answer)
            return {
                "success": True,
                "result": answer,
                "agent": self.get_agent_id(),
                "fallback": "python_stdlib",
            }
        except Exception as e:
            print(f"CLINE BRIDGE ERROR: {repr(e)}", flush=True)
            return {
                "success": False,
                "error": str(e),
                "agent": self.get_agent_id(),
            }


def main():
    """Entry point for running the bridge directly."""
    import argparse

    parser = argparse.ArgumentParser(description="ARTHURCORP Cline Agent Bridge")
    parser.add_argument("--port", type=int, help="Port to listen on")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind to")
    args = parser.parse_args()

    bridge = ClineBridge(port=args.port, host=args.host)
    bridge.start()


if __name__ == "__main__":
    main()
