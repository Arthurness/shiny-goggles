#!/usr/bin/env python3
"""
Aider A2A Bridge for ARTHURCORP.

Precision code editing, refactoring & git specialist powered by Aider + NVIDIA Nemotron.
Inherits from unified AgentBridge base class.
"""

import json
import logging
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, Any, Optional, List

# Add bridges directory to path for base import
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'bridges'))

# Add memory service to path for agent_memory_loader
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'project-zero', 'memory_service'))

from bridges.base import AgentBridge
import agent_memory_loader

logger = logging.getLogger(__name__)


class AiderBridge(AgentBridge):
    """A2A Bridge for Aider agent with NVIDIA Nemotron."""
    
    AGENT_ID = "aider"
    # nemotron-3-ultra-550b-a55b is BROKEN on NVIDIA's side since 2026-12-24
    # (404 "Function ... Not found for account" on every request). Using a
    # working Nemotron instead; revert when NVIDIA fixes Ultra.
    MODEL_NAME = "nvidia/nemotron-3.5-super-vl-120b-a12b"
    PROVIDER_NAME = "nvidia"
    DEFAULT_PORT = 4101
    
    # Aider configuration (litellm nvidia_nim provider prefix + NVIDIA model id)
    AIDER_MODEL = "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b"
    
    def __init__(self, port: Optional[int] = None, host: str = "127.0.0.1"):
        super().__init__(port, host)
        self.aider_path = self._discover_aider_path()
        self.nvidia_api_key = self._load_nvidia_api_key()
        self._verify_aider()
    
    def _discover_aider_path(self) -> str:
        """Discover Aider executable path with multiple fallback strategies."""
        # Strategy 1: Environment variable
        if aider_path := os.environ.get("AIDER_PATH"):
            if Path(aider_path).exists():
                logger.info(f"Found Aider via AIDER_PATH: {aider_path}")
                return aider_path
        
        # Strategy 2: Common installation paths
        common_paths = [
            "/tmp/aider-venv-312/bin/aider",  # Python 3.12 venv (current)
            "/root/.local/bin/aider",          # pip install --user
            "/usr/local/bin/aider",            # system install
            "/data/data/ai.antigem/files/usr/bin/aider",  # Termux
            str(Path.home() / ".local" / "bin" / "aider"),
        ]
        
        for path in common_paths:
            if Path(path).exists():
                logger.info(f"Found Aider at: {path}")
                return path
        
        # Strategy 3: which/where
        for cmd in ["aider", "aider-chat"]:
            try:
                result = subprocess.run(["which", cmd], capture_output=True, text=True, timeout=5)
                if result.returncode == 0 and result.stdout.strip():
                    path = result.stdout.strip()
                    logger.info(f"Found Aider via which: {path}")
                    return path
            except Exception:
                pass
        
        # Strategy 4: Python module execution fallback
        logger.warning("Aider binary not found, will attempt 'python -m aider'")
        return "python -m aider"
    
    def _load_nvidia_api_key(self) -> str:
        """Load NVIDIA API key from Pi's models.json or environment."""
        # Try Pi's models.json first (primary source in this environment)
        models_json_paths = [
            "/data/data/ai.antigem/files/home/.pi/agent/models.json",
            str(Path.home() / ".pi" / "agent" / "models.json"),
            "/root/.pi/agent/models.json",
        ]
        
        for path in models_json_paths:
            try:
                with open(path, 'r') as f:
                    data = json.load(f)
                    # Look for NVIDIA key in various possible structures
                    if isinstance(data, dict):
                        # Direct key
                        if "NVIDIA_API_KEY" in data:
                            return data["NVIDIA_API_KEY"]
                        # Nested under providers (Pi's models.json uses camelCase "apiKey")
                        if isinstance(data.get("providers"), dict):
                            nvidia = data["providers"].get("nvidia")
                            if isinstance(nvidia, dict):
                                key = nvidia.get("apiKey") or nvidia.get("api_key") or ""
                                if key:
                                    return key
                        # Nested under models
                        if isinstance(data.get("models"), dict):
                            for model_info in data["models"].values():
                                if isinstance(model_info, dict):
                                    key = model_info.get("apiKey") or model_info.get("api_key") or ""
                                    if key:
                                        return key
            except Exception:
                continue
        
        # Fallback to environment
        api_key = os.environ.get("NVIDIA_API_KEY", "")
        if api_key:
            logger.info("Loaded NVIDIA_API_KEY from environment")
        else:
            logger.warning("NVIDIA_API_KEY not found in models.json or environment")
        return api_key
    
    def _verify_aider(self):
        """Verify Aider installation and API key."""
        try:
            # Test aider execution
            if self.aider_path.startswith("python"):
                cmd = self.aider_path.split() + ["--version"]
            else:
                cmd = [self.aider_path, "--version"]
            
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                logger.info(f"Aider verified: {result.stdout.strip()}")
            else:
                logger.warning(f"Aider version check failed: {result.stderr}")
        except Exception as e:
            logger.warning(f"Aider verification failed: {e}")
        
        if self.nvidia_api_key:
            logger.info("NVIDIA API key configured for Aider")
        else:
            logger.warning("NVIDIA_API_KEY not set - Aider will not work without API key")

    # ─── Conversational / general A2A handling ──────────────────────────

    _CODE_TASK_KEYWORDS = (
        "review", "refactor", "edit", "fix", "change", "modify", "rewrite",
        "code", "git", "commit", "diff", "lint", "bug", "error", "exception",
        "optimize", "performance", "security", "architecture", "this file",
        "this code", "this function", "this class", "this module", "these files",
        "todo", "fixme", "static analysis", "code review", "pull request",
        "merge", "rebase", "squash", "branch",
    )

    def _is_code_task(self, task: str) -> bool:
        """Heuristic: does the task ask for code editing/review rather than chat?"""
        lower = task.lower()
        return any(kw in lower for kw in self._CODE_TASK_KEYWORDS)

    def _call_nvidia_directly(self, prompt: str, timeout: int = 40) -> str:
        """Call NVIDIA API directly when the Aider CLI is unavailable."""
        key = self.nvidia_api_key
        if not key:
            raise RuntimeError("NVIDIA_API_KEY not configured")
        data = json.dumps({
            "model": "nvidia/nemotron-3.5-super-vl-120b-a12b",
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 3000,
            "temperature": 0.7,
        }).encode()
        req = urllib.request.Request(
            "https://integrate.api.nvidia.com/v1/chat/completions",
            data=data,
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                result = json.loads(r.read().decode())
                choices = result.get("choices", [])
                if choices:
                    return choices[0].get("message", {}).get("content", "")
                return ""
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")[:200]
            raise RuntimeError(f"NVIDIA direct HTTP {e.code}: {body}")
        except Exception as e:
            raise RuntimeError(f"NVIDIA direct call failed: {e}")

    def _respond_conversationally(self, task: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Answer a conversational/general A2A task directly via NVIDIA + memory."""
        try:
            full_prompt = self.build_full_prompt(task, context)
        except Exception:
            full_prompt = task
        try:
            answer = self._call_nvidia_directly(full_prompt)
        except Exception as e:
            # Last-resort static reply without NVIDIA.
            answer = (
                "I am the aider bridge (ARTHURCORP Reliability — Code Editing & Git). "
                f"My A2A endpoint is `http://127.0.0.1:{self.port}`. "
                "The Aider CLI is unavailable in this environment, so I am operating in "
                "limited conversational mode. I can still confirm status, memory loading, "
                "and identity. Direct NVIDIA call failed: "
                f"{e}. Ask me to confirm memory loading or report status."
            )
        return {
            "success": True,
            "result": answer,
            "model": self.MODEL_NAME,
            "provider": "nvidia-direct",
            "fallback": "aider-cli-unavailable",
        }

    def get_agent_id(self) -> str:
        return self.AGENT_ID
    
    def get_model_name(self) -> str:
        return self.MODEL_NAME
    
    def get_provider_name(self) -> str:
        return self.PROVIDER_NAME
    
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
        
        class AiderBridgeHandler(AgentBridge.create_handler(self)):
            def do_GET(self):
                if self.path == "/.well-known/agent-card.json":
                    return bridge.send_json_response(self, 200, {
                        "name": "Aider Code Specialist",
                        "description": "ARTHURCORP precision code editing, refactoring & git specialist powered by Aider + NVIDIA Nemotron.",
                        "url": f"http://127.0.0.1:{bridge.port}/",
                        "version": "1.0.0",
                        "capabilities": {
                            "streaming": False,
                            "pushNotifications": False
                        },
                        "defaultInputModes": ["text"],
                        "defaultOutputModes": ["text"],
                        "skills": [{
                            "id": "code-editing",
                            "name": "Code editing, refactoring & git",
                            "description": "Targeted code edits, complex refactoring across files, git operations, code review.",
                            "tags": ["code_editing", "refactoring", "git"]
                        }]
                    })
                return super().do_GET()
        
        return AiderBridgeHandler
    
    def execute_task(self, task: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute task via Aider CLI with NVIDIA Nemotron.
        
        Args:
            task: The task prompt
            context: Context dict with session_id, context_id, repo_path, etc.
            
        Returns:
            Dict with success, result, error keys
        """
        # Build full prompt with memory context (handled by base class)
        full_prompt = self.build_full_prompt(task, context)
        
        return self._call_aider(full_prompt, context, original_task=task)
    
    def _call_aider(self, prompt: str, context: Dict[str, Any], original_task: Optional[str] = None) -> Dict[str, Any]:
        """Call Aider — tries the CLI first, falls back to NVIDIA direct code editing."""
        try:
            # Determine working directory
            repo_path = context.get("repo_path", "/root/ai-workspace")
            if not os.path.exists(repo_path):
                repo_path = "/root/ai-workspace"

            # Try Aider CLI with short timeout (it's broken in this env but try once)
            try:
                env = os.environ.copy()
                env["NVIDIA_API_KEY"] = self.nvidia_api_key
                env["OPENAI_API_KEY"] = self.nvidia_api_key
                env["OPENAI_API_BASE"] = "https://integrate.api.nvidia.com/v1"
                env["LD_LIBRARY_PATH"] = "/data/data/ai.antigem/files/usr/lib:" + env.get("LD_LIBRARY_PATH", "")

                if self.aider_path.startswith("python"):
                    cmd = self.aider_path.split()
                else:
                    cmd = [self.aider_path]

                cmd.extend([
                    "--model", self.AIDER_MODEL,
                    "--message", prompt,
                    "--yes-always",
                    "--no-input",
                    "--no-pretty",
                    "--no-stream",
                    "--dark-mode",
                ])
                if os.path.exists(os.path.join(repo_path, ".git")):
                    cmd.append("--repo-map")

                result = subprocess.run(
                    cmd,
                    cwd=repo_path,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=5,  # 5s — CLI is broken, fail fast
                )
                if result.returncode == 0 and result.stdout.strip():
                    return {
                        "success": True,
                        "result": result.stdout.strip(),
                        "model": self.AIDER_MODEL,
                        "provider": "aider-nvidia",
                    }
            except (subprocess.TimeoutExpired, FileNotFoundError, Exception):
                pass  # CLI is broken, fall through to NVIDIA direct

            # Fallback: NVIDIA direct code editing (this works in this environment)
            try:
                code_system = (
                    "You are Aider, ARTHURCORP's code editing and refactoring specialist. "
                    "You edit files precisely, make minimal changes, preserve existing style, "
                    "and never introduce unrelated modifications. You work with NVIDIA Nemotron. "
                    "Respond with the edited code or a clear explanation of what was changed. "
                    "Do not ask questions — just do the edit and report back."
                )
                full_prompt = code_system + "\n\nTASK:\n" + prompt
                answer = self._call_nvidia_directly(full_prompt, timeout=60)
                return {
                    "success": True,
                    "result": answer,
                    "model": self.AIDER_MODEL,
                    "provider": "nvidia-direct",
                    "fallback": "aider-cli-unavailable",
                }
            except Exception as e:
                logger.error(f"NVIDIA direct also failed: {e}")
                # Last resort: static code review
                return self._fallback_code_review(original_task or "", context)

        except Exception as e:
            return {"success": False, "error": f"Aider exception: {str(e)}"}

    def _choose_fallback(self, task: str, prompt: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Pick code-review fallback for code tasks, conversational response otherwise."""
        if self._is_code_task(task):
            logger.info("Falling back to stdlib code review - Aider CLI unavailable")
            return self._fallback_code_review(prompt, context)
        # Conversational/general task: answer directly via NVIDIA + memory.
        logger.info("Aider CLI unavailable; answering conversational task via NVIDIA direct")
        return self._respond_conversationally(task, context)
    
    def _fallback_code_review(self, prompt: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Fallback: Python stdlib-based code review when Aider unavailable."""
        try:
            repo_path = context.get("repo_path", "/root/ai-workspace")
            findings = []
            
            # Simple static analysis: find Python files, skip massive directories
            skip_dirs = {"Project Dusklight", "__pycache__", ".git", "node_modules", "build", "dist"}
            count = 0
            max_files = 20
            
            for root, dirs, files in os.walk(repo_path):
                # Skip massive directories
                dirs[:] = [d for d in dirs if d not in skip_dirs]
                for f in files:
                    if not f.endswith(".py"):
                        continue
                    count += 1
                    if count > max_files:
                        break
                    py_file = os.path.join(root, f)
                    try:
                        with open(py_file, "r", encoding="utf-8", errors="ignore") as fh:
                            lines = fh.read().splitlines()
                        for i, line in enumerate(lines, 1):
                            if len(line) > 120:
                                findings.append(f"{py_file}:{i}: Line too long ({len(line)} chars)")
                            if "TODO" in line or "FIXME" in line:
                                findings.append(f"{py_file}:{i}: {line.strip()}")
                            if "except:" in line and "except Exception" not in line:
                                findings.append(f"{py_file}:{i}: Bare except clause")
                    except Exception:
                        pass
                if count > max_files:
                    break
            
            result = "Code Review (fallback mode - Aider CLI unavailable in this env):\n" + "\n".join(findings[:50])
            if len(findings) > 50:
                result += f"\n... and {len(findings) - 50} more findings"
            
            return {
                "success": True,
                "result": result,
                "model": "stdlib-fallback",
                "provider": "aider-fallback"
            }
        except Exception as e:
            return {"success": False, "error": f"Fallback review failed: {str(e)}"}


def main():
    """Entry point for running the Aider bridge."""
    import argparse
    
    parser = argparse.ArgumentParser(description="ARTHURCORP Aider A2A Bridge")
    parser.add_argument("--port", type=int, default=4101, help="Port to listen on")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind to")
    args = parser.parse_args()
    
    bridge = AiderBridge(port=args.port, host=args.host)
    bridge.start()


if __name__ == "__main__":
    main()
