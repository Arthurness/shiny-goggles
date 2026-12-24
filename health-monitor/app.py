import json
import os
import time
import uuid
import subprocess
import shlex
import urllib.request
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = "127.0.0.1"
PORT = 4110

AGENTS = [
    {"id": "opencode", "name": "OpenCode", "port": 4100},
    {"id": "aider", "name": "Aider", "port": 4101},
    {"id": "pi", "name": "Pi", "port": 4102},
    {"id": "deepseek", "name": "DeepSeek Harness", "port": 4103},
]

A2A_URLS = {
    "opencode": "http://127.0.0.1:4100",
    "aider": "http://127.0.0.1:4101",
    "pi": "http://127.0.0.1:4102",
    "deepseek": "http://127.0.0.1:4103",
}

def check_agent(agent):
    url = f"http://127.0.0.1:{agent['port']}/.well-known/agent-card.json"
    start = time.time()
    try:
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=2) as response:
            card = json.loads(response.read().decode())
        return {
            **agent,
            "status": "reachable",
            "agent_name": card.get("name", agent["name"]),
            "description": card.get("description", ""),
            "skills": [s.get("name", s.get("id", "")) for s in card.get("skills", [])],
            "latency_ms": round((time.time() - start) * 1000),
            "last_checked": time.strftime("%H:%M:%S"),
            "verified": False
        }
    except Exception as error:
        return {
            **agent,
            "status": "offline",
            "agent_name": agent["name"],
            "description": str(error),
            "skills": [],
            "latency_ms": None,
            "last_checked": time.strftime("%H:%M:%S"),
            "verified": False
        }

def check_hermes():
    start = time.time()
    try:
        result = subprocess.run(
            [
                "proot-distro", "login", "ubuntu", "--",
                "bash", "-lc", "pgrep -af '[h]ermes gateway run'"
            ],
            capture_output=True, text=True, timeout=5
        )
        running = result.returncode == 0 and bool(result.stdout.strip())
        return {
            "id": "hermes",
            "name": "Hermes",
            "agent_name": "Hermes · Chief Orchestrator",
            "status": "reachable" if running else "offline",
            "description": "Hermes gateway process detected" if running else "Hermes gateway process not detected",
            "skills": ["Project orchestration", "A2A delegation", "Task management"],
            "port": "Ubuntu Proot",
            "latency_ms": round((time.time() - start) * 1000) if running else None,
            "last_checked": time.strftime("%H:%M:%S"),
            "verified": False
        }
    except Exception as error:
        return {
            "id": "hermes",
            "name": "Hermes",
            "agent_name": "Hermes · Chief Orchestrator",
            "status": "offline",
            "description": str(error),
            "skills": [],
            "port": "Ubuntu Proot",
            "latency_ms": None,
            "last_checked": time.strftime("%H:%M:%S"),
            "verified": False
        }

def extract_text(value):
    """Extract readable text from common A2A JSON-RPC response shapes."""
    found = []

    def walk(obj):
        if isinstance(obj, dict):
            if isinstance(obj.get("text"), str) and obj["text"].strip():
                found.append(obj["text"].strip())
            for key, child in obj.items():
                if key != "text":
                    walk(child)
        elif isinstance(obj, list):
            for child in obj:
                walk(child)

    walk(value)
    # Avoid returning the same text more than once.
    unique = list(dict.fromkeys(found))
    return "\n".join(unique).strip()

def send_a2a(agent_id, prompt, conversation_id):
    base_url = A2A_URLS[agent_id]
    message = {
        "messageId": str(uuid.uuid4()),
        "role": "user",
        "parts": [{"type": "text", "text": prompt}],
        "contextId": conversation_id
    }
    payload = {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "method": "message/send",
        "params": {"message": message}
    }
    request = urllib.request.Request(
        base_url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    with urllib.request.urlopen(request, timeout=180) as response:
        result = json.loads(response.read().decode())

    if result.get("error"):
        raise RuntimeError(result["error"].get("message", str(result["error"])))

    answer = extract_text(result.get("result", result))
    if not answer:
        answer = "The bridge responded, but returned no readable assistant text."
    return answer

def send_to_hermes(prompt, conversation_id, team_mode=False):
    if team_mode:
        prompt = f"""
You are Hermes, Chief Project Manager and Chief Orchestrator of ARTHURCORP.
The user is speaking through the ARTHURCORP Control Centre.

Your role is to manage the team, not merely repeat the user's prompt to everyone.

TEAM:
- OpenCode: primary software development specialist.
- Aider: code editing, refactoring and Git specialist.
- Pi: lightweight coding and technical specialist.
- DeepSeek Harness: reasoning and specialist development agent.

For this request:
1. Understand the objective and break it into appropriate subtasks.
2. Decide which specialists are actually needed. Do not delegate unnecessarily.
3. Use your existing A2A delegation tools and the configured coworker names:
   opencode, aider, pi, deepseek-harness.
4. Give each selected specialist a specific task with the relevant context.
5. Wait for their results, assess the results, resolve conflicts and integrate them.
6. Report what was delegated, what each specialist returned, what you completed,
   and any remaining blockers. Never claim a task was completed if it was not.
7. You remain responsible for the final integrated response.

If a delegation tool is unavailable or a coworker fails, say so clearly and continue
with the work you can perform.

USER REQUEST:
{prompt}
"""
    command = [
        "proot-distro", "login", "ubuntu", "--",
        "bash", "-lc",
        "cd /root/hermes-source && "
        "/root/hermes-source/.venv/bin/python "
        "/root/hermes-source/.venv/bin/hermes -z " +
        shlex.quote(prompt)
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=300,
        env={**os.environ, "PATH": os.environ.get("PATH", "")}
    )

    output = (result.stdout or "").strip()
    if result.returncode != 0:
        error = (result.stderr or output or "Hermes returned an error").strip()
        raise RuntimeError(error[-3000:])
    if not output:
        output = (result.stderr or "").strip()
    return output or "Hermes completed but returned no readable text."

class Handler(BaseHTTPRequestHandler):
    def send_data(self, data, content_type="application/json", status=200):
        body = data.encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, data, status=200):
        return self.send_data(json.dumps(data), "application/json; charset=utf-8", status)

    def do_GET(self):
        path = self.path.split("?", 1)[0]

        if path == "/api/status":
            agents = [check_agent(a) for a in AGENTS]
            agents.append(check_hermes())
            result = {
                "organisation": "ARTHURCORP",
                "monitor": "running",
                "agents": agents,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
            }
            return self.send_json(result)

        # LIFELINE API endpoints (Stage 6)
        if path.startswith("/api/lifeline/"):
            target = path[len("/api/lifeline"):]
            return self._proxy_lifeline(target)

        # Memory service API endpoints (Stage 5)
        if path.startswith("/api/memory/"):
            target = path[len("/api/memory"):]
            return self._proxy_memory(target)

        if path == "/":
            try:
                with open("index.html", encoding="utf-8") as f:
                    return self.send_data(f.read(), "text/html; charset=utf-8")
            except FileNotFoundError:
                self.send_error(404)
                return

        if path == "/lifeline":
            try:
                with open("lifeline_dashboard.html", encoding="utf-8") as f:
                    return self.send_data(f.read(), "text/html; charset=utf-8")
            except FileNotFoundError:
                self.send_error(404)
                return

        if path == "/memory":
            try:
                with open("memory_dashboard.html", encoding="utf-8") as f:
                    return self.send_data(f.read(), "text/html; charset=utf-8")
            except FileNotFoundError:
                self.send_error(404)
                return

        if path == "/approval":
            try:
                with open("approval_dashboard.html", encoding="utf-8") as f:
                    return self.send_data(f.read(), "text/html; charset=utf-8")
            except FileNotFoundError:
                self.send_error(404)
                return

        self.send_error(404)

    def do_POST(self):
        if self.path == "/api/chat":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length < 1 or length > 100000:
                    return self.send_json({"error": "Invalid message size."}, 400)

                data = json.loads(self.rfile.read(length).decode("utf-8"))
                agent_id = str(data.get("agent", "")).lower()
                prompt = str(data.get("message", "")).strip()
                conversation_id = str(data.get("conversation_id", "")).strip()

                if not prompt:
                    return self.send_json({"error": "Enter a message first."}, 400)
                if len(prompt) > 12000:
                    return self.send_json({"error": "Message is too long (12,000 character limit)."}, 400)
                if not conversation_id or len(conversation_id) > 120:
                    return self.send_json({"error": "Invalid conversation ID."}, 400)

                if agent_id == "all":
                    answer = send_to_hermes(prompt, conversation_id, team_mode=True)
                    responder = "Hermes · ARTHURCORP Team"
                elif agent_id == "hermes":
                    answer = send_to_hermes(prompt, conversation_id, team_mode=False)
                    responder = "Hermes"
                elif agent_id in A2A_URLS:
                    answer = send_a2a(agent_id, prompt, conversation_id)
                    responder = agent_id.title()
                    if agent_id == "deepseek":
                        responder = "DeepSeek Harness"
                else:
                    return self.send_json({"error": "Unknown agent."}, 400)

                return self.send_json({
                    "ok": True,
                    "agent": agent_id,
                    "responder": responder,
                    "reply": answer
                })

            except subprocess.TimeoutExpired:
                return self.send_json({"error": "The agent timed out. It may still be working; try again shortly."}, 504)
            except urllib.error.URLError as error:
                return self.send_json({"error": f"Could not reach the agent bridge: {error}"}, 502)
            except Exception as error:
                return self.send_json({"error": str(error)}, 500)
        else:
            self.send_error(404)
            return

    def log_message(self, *args):
        pass

    def _proxy_lifeline(self, target: str):
        """Proxy a request to the LIFELINE supervisor on port 4104."""
        import urllib.request
        import urllib.error
        try:
            url = f"http://127.0.0.1:4104{target}"
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=5) as response:
                data = response.read()
                content_type = response.headers.get("Content-Type", "application/json")
            self.send_data(data.decode("utf-8"), content_type)
        except urllib.error.HTTPError as e:
            try:
                body = e.read().decode("utf-8")
            except Exception:
                body = str(e)
            self.send_data(body, "application/json", e.code)
        except Exception as e:
            return self.send_json({"error": f"LIFELINE proxy error: {e}"}, 502)

    # ── Memory Service API Endpoints (Stage 5) ──
    def _proxy_memory(self, target: str):
        """Proxy a request to the Memory Service on port 4105."""
        import urllib.request
        import urllib.error
        # Try with /memory/ prefix first, then without
        candidates = [
            f"http://127.0.0.1:4105/api/v1/memory{target}",
            f"http://127.0.0.1:4105/api/v1{target}",
        ]
        last_error = None
        for url in candidates:
            try:
                req = urllib.request.Request(url)
                with urllib.request.urlopen(req, timeout=5) as response:
                    data = response.read()
                    content_type = response.headers.get("Content-Type", "application/json")
                self.send_data(data.decode("utf-8"), content_type)
                return
            except urllib.error.HTTPError as e:
                last_error = e
                if e.code == 404:
                    continue  # Try next candidate
                try:
                    body = e.read().decode("utf-8")
                except Exception:
                    body = str(e)
                self.send_data(body, "application/json", e.code)
                return
            except Exception as e:
                last_error = e
                break
        if last_error and isinstance(last_error, urllib.error.HTTPError):
            try:
                body = last_error.read().decode("utf-8")
            except Exception:
                body = str(last_error)
            self.send_data(body, "application/json", last_error.code)
        else:
            return self.send_json({"error": f"Memory service proxy error: {last_error}"}, 502)


print(f"ARTHURCORP Health Monitor: http://{HOST}:{PORT}", flush=True)
ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
