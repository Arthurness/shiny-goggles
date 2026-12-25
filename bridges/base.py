"""
Unified Bridge Base Class for ARTHURCORP A2A Agents.

Provides common functionality for all agent bridges:
- Memory loading (organisation + individual)
- A2A protocol handling
- HTTP server setup
- Error handling and logging
- Request/response formatting
"""

from abc import ABC, abstractmethod
import json
import logging
import os
import sys
from http.server import HTTPServer, BaseHTTPRequestHandler
from typing import Dict, Any, Optional, List
from urllib.parse import urlparse, parse_qs

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class AgentBridge(ABC):
    """Abstract base class for all ARTHURCORP A2A agent bridges."""
    
    # Class-level configuration - override in subclasses
    AGENT_ID: str = "unknown"
    MODEL_NAME: str = "unknown"
    PROVIDER_NAME: str = "unknown"
    DEFAULT_PORT: int = 4100
    MEMORY_DIR: str = "/root/ai-workspace/memory"
    ORG_MEMORY_FILE: str = "/root/ai-workspace/ARTHURCORP_TEAM_MEMORY.md"
    
    def __init__(self, port: Optional[int] = None, host: str = "127.0.0.1"):
        self.port = port or self.DEFAULT_PORT
        self.host = host
        self.server: Optional[HTTPServer] = None
        self._memory_cache: Dict[str, str] = {}
        self._memory_loaded = False
        
    @abstractmethod
    def execute_task(self, task: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute a task using the underlying agent.
        
        Args:
            task: The task prompt/instruction
            context: Additional context (session_id, context_id, etc.)
            
        Returns:
            Dict with keys: success (bool), result (str), error (str, optional)
        """
        pass
    
    @abstractmethod
    def get_agent_id(self) -> str:
        """Return the agent identifier (e.g., 'opencode', 'aider', 'pi')."""
        pass
    
    @abstractmethod
    def get_model_name(self) -> str:
        """Return the model name used by this agent."""
        pass
    
    @abstractmethod
    def get_provider_name(self) -> str:
        """Return the provider name (e.g., 'nvidia', 'openai')."""
        pass
    
    # ==================== Memory Loading ====================
    
    def load_memory_files(self) -> Dict[str, str]:
        """
        Load organisation memory and individual agent memory.
        Returns dict with 'org_memory' and 'agent_memory' keys.
        """
        if self._memory_loaded:
            return self._memory_cache
            
        memories = {}
        
        # Load organisation memory
        try:
            with open(self.ORG_MEMORY_FILE, 'r') as f:
                memories['org_memory'] = f.read()
            logger.info(f"Loaded organisation memory from {self.ORG_MEMORY_FILE}")
        except FileNotFoundError:
            logger.warning(f"Organisation memory file not found: {self.ORG_MEMORY_FILE}")
            memories['org_memory'] = ""
        except Exception as e:
            logger.error(f"Error loading organisation memory: {e}")
            memories['org_memory'] = ""
        
        # Load individual agent memory
        agent_memory_path = os.path.join(self.MEMORY_DIR, f"agent-{self.get_agent_id()}.md")
        try:
            with open(agent_memory_path, 'r') as f:
                memories['agent_memory'] = f.read()
            logger.info(f"Loaded agent memory from {agent_memory_path}")
        except FileNotFoundError:
            logger.warning(f"Agent memory file not found: {agent_memory_path}")
            memories['agent_memory'] = ""
        except Exception as e:
            logger.error(f"Error loading agent memory: {e}")
            memories['agent_memory'] = ""
        
        self._memory_cache = memories
        self._memory_loaded = True
        return memories
    
    def get_memory_context(self) -> str:
        """Get formatted memory context for prepending to prompts."""
        memories = self.load_memory_files()
        parts = []
        
        if memories.get('org_memory'):
            parts.append("=== ARTHURCORP ORGANISATION MEMORY ===")
            parts.append(memories['org_memory'])
            parts.append("")
        
        if memories.get('agent_memory'):
            parts.append(f"=== {self.get_agent_id().upper()} INDIVIDUAL MEMORY ===")
            parts.append(memories['agent_memory'])
            parts.append("")
        
        return "\n".join(parts)
    
    def build_full_prompt(self, task: str, context: Dict[str, Any]) -> str:
        """Build the complete prompt with memory context prepended."""
        memory_context = self.get_memory_context()
        
        # Add session/context info if available
        context_parts = []
        if context.get('context_id'):
            context_parts.append(f"Context ID: {context['context_id']}")
        if context.get('session_id'):
            context_parts.append(f"Session ID: {context['session_id']}")
        if context.get('task_id'):
            context_parts.append(f"Task ID: {context['task_id']}")
        
        context_header = ""
        if context_parts:
            context_header = "=== TASK CONTEXT ===\n" + "\n".join(context_parts) + "\n\n"
        
        return f"{memory_context}{context_header}=== TASK ===\n{task}"
    
    # ==================== HTTP Server ====================
    
    def create_handler(self):
        """Create the HTTP request handler class for this bridge."""
        bridge = self
        
        class BridgeHandler(BaseHTTPRequestHandler):
            def do_POST(self):
                bridge.handle_request(self)

            def do_GET(self):
                if self.path == "/health":
                    try:
                        self.send_response(200)
                        self.send_header("Content-Type", "application/json")
                        self.end_headers()
                        self.wfile.write(json.dumps({
                            "status": "healthy",
                            "agent": bridge.get_agent_id(),
                            "model": bridge.get_model_name(),
                            "provider": bridge.get_provider_name()
                        }).encode())
                    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                        pass
                else:
                    try:
                        self.send_response(404)
                        self.end_headers()
                    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                        pass

            def log_message(self, format, *args):
                logger.info(f"{self.client_address[0]} - {format % args}")
        
        return BridgeHandler
    
    def handle_request(self, handler: BaseHTTPRequestHandler):
        """Handle incoming A2A request."""
        try:
            # Parse request
            content_length = int(handler.headers.get('Content-Length', 0))
            if content_length == 0:
                self.send_error_response(handler, 400, "Empty request body")
                return
            
            body = handler.rfile.read(content_length).decode('utf-8')
            request_data = json.loads(body)
            
            # Extract task and context
            task = request_data.get('task', '')
            context = request_data.get('context', {})
            
            if not task:
                self.send_error_response(handler, 400, "Missing 'task' field")
                return
            
            logger.info(f"Received task for {self.get_agent_id()}: {task[:100]}...")
            
            # Execute task
            result = self.execute_task(task, context)
            
            # Send response
            self.send_json_response(handler, 200, result)
            
        except json.JSONDecodeError:
            self.send_error_response(handler, 400, "Invalid JSON")
        except Exception as e:
            logger.exception(f"Error handling request: {e}")
            self.send_error_response(handler, 500, f"Internal server error: {str(e)}")
    
    def send_json_response(self, handler: BaseHTTPRequestHandler, status: int, data: Dict[str, Any]):
        """Send JSON response."""
        try:
            handler.send_response(status)
            handler.send_header("Content-Type", "application/json")
            handler.end_headers()
            handler.wfile.write(json.dumps(data).encode())
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # Client disconnected before we finished writing — not a real error
            pass

    def send_error_response(self, handler: BaseHTTPRequestHandler, status: int, message: str):
        """Send error response."""
        try:
            self.send_json_response(handler, status, {
                "success": False,
                "error": message,
                "agent": self.get_agent_id()
            })
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
    
    def start(self):
        """Start the HTTP server."""
        handler_class = self.create_handler()
        self.server = HTTPServer((self.host, self.port), handler_class)
        logger.info(f"Starting {self.get_agent_id()} bridge on {self.host}:{self.port}")
        logger.info(f"Model: {self.get_model_name()}, Provider: {self.get_provider_name()}")
        try:
            self.server.serve_forever()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # Client disconnected — not a server error, keep running
            pass
    
    def stop(self):
        """Stop the HTTP server."""
        if self.server:
            self.server.shutdown()
            logger.info(f"Stopped {self.get_agent_id()} bridge")


def main():
    """Entry point for running the bridge directly."""
    import argparse
    
    parser = argparse.ArgumentParser(description="ARTHURCORP Agent Bridge")
    parser.add_argument("--port", type=int, help="Port to listen on")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind to")
    args = parser.parse_args()
    
    # This will be overridden by subclasses
    bridge = AgentBridge(port=args.port, host=args.host)
    bridge.start()


if __name__ == "__main__":
    main()
