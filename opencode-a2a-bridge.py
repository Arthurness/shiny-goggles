#!/usr/bin/env python3
"""
OpenCode A2A Bridge for ARTHURCORP.

Connects to OpenCode server (port 4096) and provides NVIDIA direct API fallback.
Inherits from unified AgentBridge base class.
"""

import json
import logging
import os
import requests
import subprocess
import sys
import time
import uuid
from typing import Dict, Any, Optional, List

# Add bridges directory to path for base import
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'bridges'))

# Add memory service to path for agent_memory_loader
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'project-zero', 'memory_service'))

from bridges.base import AgentBridge
import agent_memory_loader

logger = logging.getLogger(__name__)


class OpencodeBridge(AgentBridge):
    """A2A Bridge for OpenCode agent with NVIDIA direct fallback."""
    
    AGENT_ID = "opencode"
    MODEL_NAME = "nvidia/nemotron-3.5-lightning-30b-a3b"
    PROVIDER_NAME = "nvidia"
    DEFAULT_PORT = 4100
    
    # OpenCode server configuration
    OPENCODE_SERVER_URL = "http://127.0.0.1:4097"
    OPENCODE_API_KEY = os.environ.get("OPENCODE_API_KEY", "")
    
    # NVIDIA direct API configuration
    NVIDIA_API_KEY = os.environ.get("NVIDIA_API_KEY", "")
    NVIDIA_API_BASE = "https://integrate.api.nvidia.com/v1"
    NVIDIA_MODEL = "nvidia/nemotron-3.5-lightning-30b-a3b"
    
    # Try to load API key from Pi's models.json if env var not set
    if not NVIDIA_API_KEY:
        try:
            import json as _json
            _models_path = "/data/data/ai.antigem/files/home/.pi/agent/models.json"
            with open(_models_path, 'r') as _f:
                _models_data = _json.load(_f)
            NVIDIA_API_KEY = _models_data.get("providers", {}).get("nvidia", {}).get("apiKey", "")
        except Exception:
            pass
    
    def __init__(self, port: Optional[int] = None, host: str = "127.0.0.1"):
        super().__init__(port, host)
        self.session_id: Optional[str] = None
        self._verify_connections()
    
    def _verify_connections(self):
        """Verify connectivity to OpenCode server and NVIDIA API."""
        # Check OpenCode server
        try:
            resp = requests.get(f"{self.OPENCODE_SERVER_URL}/health", timeout=5)
            if resp.status_code == 200:
                logger.info("OpenCode server connection verified")
            else:
                logger.warning(f"OpenCode server returned {resp.status_code}")
        except Exception as e:
            logger.warning(f"OpenCode server not reachable: {e}")
        
        # Check NVIDIA API key
        if self.NVIDIA_API_KEY:
            logger.info("NVIDIA API key configured for direct fallback")
        else:
            logger.warning("NVIDIA_API_KEY not set - direct fallback unavailable")
    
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
        
        class OpencodeBridgeHandler(AgentBridge.create_handler(self)):
            def do_GET(self):
                if self.path == "/.well-known/agent-card.json":
                    return bridge.send_json_response(self, 200, {
                        "name": "OpenCode Development Specialist",
                        "description": "ARTHURCORP primary software development specialist powered by OpenCode.",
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
                            "description": "Primary feature development, large-scale implementation, complex multi-file development, end-to-end feature delivery.",
                            "tags": ["coding", "software_development"]
                        }]
                    })
                return super().do_GET()
        
        return OpencodeBridgeHandler
    
    def execute_task(self, task: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute task via OpenCode server with NVIDIA direct fallback.
        
        Args:
            task: The task prompt
            context: Context dict with session_id, context_id, etc.
            
        Returns:
            Dict with success, result, error keys
        """
        # Build full prompt with memory context
        full_prompt = self.build_full_prompt(task, context)
        
        # Try OpenCode server first
        result = self._call_opencode_server(full_prompt, context)
        if result.get("success"):
            return result
        
        logger.warning(f"OpenCode server failed: {result.get('error')}, trying NVIDIA direct fallback")
        
        # Fallback to NVIDIA direct API
        return self._call_nvidia_direct(full_prompt, context)
    
    def _call_opencode_server(self, prompt: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Call OpenCode server API."""
        try:
            # Prepare request
            headers = {"Content-Type": "application/json"}
            if self.OPENCODE_API_KEY:
                headers["Authorization"] = f"Bearer {self.OPENCODE_API_KEY}"
            
            # Use or create session
            session_id = context.get("session_id") or self.session_id
            if not session_id:
                session_id = str(uuid.uuid4())
                self.session_id = session_id
            
            payload = {
                "prompt": prompt,
                "session_id": session_id,
                "model": self.MODEL_NAME,
                "temperature": 0.7,
                "max_tokens": 8192
            }
            
            # Make request
            resp = requests.post(
                f"{self.OPENCODE_SERVER_URL}/v1/chat/completions",
                headers=headers,
                json=payload,
                timeout=120
            )
            
            if resp.status_code == 200:
                data = resp.json()
                # Extract response text (OpenAI-compatible format)
                choices = data.get("choices", [])
                if choices:
                    content = choices[0].get("message", {}).get("content", "")
                    return {
                        "success": True,
                        "result": content,
                        "session_id": session_id,
                        "model": self.MODEL_NAME,
                        "provider": "opencode-server"
                    }
                else:
                    return {"success": False, "error": "No choices in response"}
            
            elif resp.status_code == 401:
                return {"success": False, "error": "OpenCode server authentication failed (401)"}
            else:
                return {"success": False, "error": f"OpenCode server error: {resp.status_code} - {resp.text}"}
                
        except requests.Timeout:
            return {"success": False, "error": "OpenCode server timeout"}
        except requests.ConnectionError:
            return {"success": False, "error": "OpenCode server connection refused"}
        except Exception as e:
            return {"success": False, "error": f"OpenCode server exception: {str(e)}"}
    
    def _call_nvidia_direct(self, prompt: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Call NVIDIA API directly as fallback."""
        if not self.NVIDIA_API_KEY:
            return {
                "success": False,
                "error": "NVIDIA_API_KEY not configured - cannot use direct fallback"
            }
        
        try:
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.NVIDIA_API_KEY}"
            }
            
            payload = {
                "model": self.NVIDIA_MODEL,
                "messages": [
                    {"role": "system", "content": "You are OpenCode, a software development specialist for ARTHURCORP."},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.7,
                "max_tokens": 8192,
                "stream": False
            }
            
            resp = requests.post(
                f"{self.NVIDIA_API_BASE}/chat/completions",
                headers=headers,
                json=payload,
                timeout=120
            )
            
            if resp.status_code == 200:
                data = resp.json()
                choices = data.get("choices", [])
                if choices:
                    content = choices[0].get("message", {}).get("content", "")
                    return {
                        "success": True,
                        "result": content,
                        "model": self.NVIDIA_MODEL,
                        "provider": "nvidia-direct"
                    }
                else:
                    return {"success": False, "error": "No choices in NVIDIA response"}
            
            else:
                return {"success": False, "error": f"NVIDIA API error: {resp.status_code} - {resp.text}"}
                
        except requests.Timeout:
            return {"success": False, "error": "NVIDIA API timeout"}
        except Exception as e:
            return {"success": False, "error": f"NVIDIA API exception: {str(e)}"}


def main():
    """Entry point for running the OpenCode bridge."""
    import argparse
    
    parser = argparse.ArgumentParser(description="ARTHURCORP OpenCode A2A Bridge")
    parser.add_argument("--port", type=int, default=4100, help="Port to listen on")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind to")
    args = parser.parse_args()
    
    bridge = OpencodeBridge(port=args.port, host=args.host)
    bridge.start()


if __name__ == "__main__":
    main()
