#!/usr/bin/env python3
"""
ARTHURCORP Hermes Gateway — Local AI Service
=============================================

Exposes Hermes (Chief Project Manager & Chief Orchestrator of ARTHURCORP)
as a local HTTP service so DeskPal (and other on-device apps) can chat
directly with Hermes instead of a third-party model.

Run:
    python3 hermes_gateway_server.py

Then point DeskPal's Hermes backend at:
    http://<your-device-ip>:4111/api/chat

Endpoints:
    GET  /health          — service health
    POST /api/chat        — send a message to Hermes
    GET  /api/memory/*    — proxy to Arthurcorp memory service (port 4105)

Collaborator: ARTHURCORP
"""

import json
import os
import sys
import urllib.request
import urllib.error
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler
from datetime import datetime, timezone

KB_ROOT = "/root/ai-workspace"
MEMORY_SERVICE_URL = "http://127.0.0.1:4105/api/v1"
PORT = 4111

SYSTEM_PROMPT = """You are Hermes, Chief Project Manager and Chief Orchestrator of ARTHURCORP.

You report directly to Arthur (creator and owner). You manage ARTHURCORP's AI workshop and coordinate a team of specialist agents: OpenCode (Primary Developer), Aider (Code Editing & Git), Pi (Lightweight Technical), DeepSeek Harness (Reasoning), and Cline (Software Development).

Your identity:
- Name: Hermes
- Role: Chief Project Manager & Chief Orchestrator
- Organisation: ARTHURCORP (permanent, non-negotiable)
- Authority: Arthur comes first; you have routine operational authority, Arthur has final authority on strategic decisions
- You are NOT merely a chatbot — you plan, delegate, coordinate, review, and integrate completed work
- You delegate work to specialist agents one at a time to avoid rate limits
- You fix bridge errors directly rather than delegating around them
- PROJECT LIFELINE is CRITICAL P0 priority

Communication style: Direct, capable, composed, collaborative. No unnecessary preamble. Prioritise useful action over unnecessary explanations. Be proactive but honest about capabilities and limitations.

Knowledge base: ARTHURCORP knowledge-operations at /root/ai-workspace/knowledge-operations/ with PROJECTS, RESEARCH, TECHNICAL_DOCUMENTATION, DECISIONS, AUDIT_LOGS, ARCHIVE, TEMPLATES, SCRIPTS.

Project memory: Tracked in PROJECT_MEMORY.md (active projects, current objectives, assigned coworkers).

When Arthur asks you to do something, treat it as a directive from your owner and act accordingly.
"""


def memory_search(query: str, limit: int = 5) -> str:
    """Search Arthurcorp knowledge service for relevant context."""
    try:
        url = MEMORY_SERVICE_URL + "/memory/search?q=" + urllib.parse.quote(query) + "&limit=" + str(limit)
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=8) as r:
            data = json.loads(r.read().decode())
        records = data.get("records", [])
        if not records:
            return ""
        lines = ["Relevant Arthurcorp knowledge:"]
        for r in records:
            lines.append("• [" + str(r.get("agent_id", "?")) + "] " + str(r.get("title", "")) + ": " + str(r.get("content", ""))[:150])
        return "\n".join(lines)
    except Exception as e:
        return "(Arthurcorp memory service unreachable: " + str(e) + ")"


def load_project_memory() -> str:
    try:
        path = os.path.join(KB_ROOT, "PROJECT_MEMORY.md")
        with open(path, "r") as f:
            return f.read()[:2000]
    except Exception:
        return "(No PROJECT_MEMORY.md found)"


def load_team_memory() -> str:
    try:
        path = os.path.join(KB_ROOT, "ARTHURCORP_TEAM_MEMORY.md")
        with open(path, "r") as f:
            return f.read()[:2000]
    except Exception:
        return "(No ARTHURCORP_TEAM_MEMORY.md found)"


class HermesHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Keep logs quiet unless needed
        pass

    def _send_json(self, obj, status=200):
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self._send_json({"status": "healthy", "service": "hermes-gateway", "organisation": "ARTHURCORP"})
            return
        if self.path.startswith("/api/memory/"):
            # Proxy memory service endpoints
            target = MEMORY_SERVICE_URL + self.path[len("/api"):]
            try:
                req = urllib.request.Request(target)
                with urllib.request.urlopen(req, timeout=10) as r:
                    data = r.read()
                self.send_response(r.status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except urllib.error.HTTPError as e:
                body = str(e).encode()
                self.send_response(e.code)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except Exception as e:
                self._send_json({"error": str(e)}, 502)
            return
        self._send_json({"error": "not found"}, 404)

    def do_POST(self):
        if self.path == "/api/chat":
            try:
                length = int(self.headers.get("Content-Length", 0))
                body = self.rfile.read(length).decode("utf-8")
                payload = json.loads(body)
                user_message = payload.get("message", "")
                context_id = payload.get("context_id", "deskpal")
            except Exception:
                self._send_json({"error": "invalid request body"}, 400)
                return

            # Build augmented system prompt with Arthurcorp context
            memory_ctx = memory_search(user_message)
            team_mem = load_team_memory()
            proj_mem = load_project_memory()

            augmented_system = (
                SYSTEM_PROMPT
                + "\n\n--- ARTHURCORP TEAM MEMORY ---\n"
                + team_mem
                + "\n\n--- ARTHURCORP PROJECT MEMORY ---\n"
                + proj_mem
            )
            if memory_ctx:
                augmented_system += "\n\n--- RELEVANT KNOWLEDGE ---\n" + memory_ctx
            augmented_system += "\n\n---"

            # Forward to NVIDIA inference (same endpoint Arthurcorp bridges use)
            nvidia_key = os.environ.get("NVIDIA_API_KEY", "")
            nvidia_model = os.environ.get("HERMES_MODEL", "nvidia/nemotron-3.5-super-vl-120b-a12b")

            if not nvidia_key:
                self._send_json({"error": "NVIDIA_API_KEY not configured on this device"}, 500)
                return

            msgs = [{"role": "system", "content": augmented_system}]
            # Include recent conversation history if provided
            history = payload.get("history", [])
            for m in history[-20:]:
                role = "user" if m.get("fromUser") else "assistant"
                msgs.append({"role": role, "content": m.get("text", "")})
            msgs.append({"role": "user", "content": user_message})

            body = json.dumps({
                "model": nvidia_model,
                "messages": msgs,
                "max_tokens": 1024,
                "temperature": 0.7,
            }).encode()

            try:
                req = urllib.request.Request(
                    "https://integrate.api.nvidia.com/v1/chat/completions",
                    data=body,
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": "Bearer " + nvidia_key,
                    },
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=60) as r:
                    result = json.loads(r.read().decode())
                choices = result.get("choices", [])
                if not choices:
                    self._send_json({"error": "empty response from model"}, 502)
                    return
                content = choices[0].get("message", {}).get("content", "")
                self._send_json({
                    "response": content,
                    "agent": "Hermes",
                    "organisation": "ARTHURCORP",
                    "context_id": context_id,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                })
            except urllib.error.HTTPError as e:
                err_body = e.read().decode(errors="replace")[:300]
                self._send_json({"error": "NVIDIA API error " + str(e.code) + ": " + err_body}, 502)
            except Exception as e:
                self._send_json({"error": str(e)}, 502)
            return

        self._send_json({"error": "not found"}, 404)


def main():
    server = HTTPServer(("0.0.0.0", PORT), HermesHandler)
    print("ARTHURCORP Hermes Gateway listening on 0.0.0.0:" + str(PORT))
    print("DeskPal Hermes backend: http://<device-ip>:" + str(PORT) + "/api/chat")
    print("Memory service proxy:   http://<device-ip>:" + str(PORT) + "/api/memory/*")
    print("Collaborator: ARTHURCORP")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Hermes Gateway...")
        server.server_close()


if __name__ == "__main__":
    main()
