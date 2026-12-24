#!/usr/bin/env python3
"""Minimal HTTP server for Control Centre v2 - no pydantic dependency."""

import http.server
import json
import os
import socketserver
import urllib.request
import urllib.parse
from datetime import datetime

WORKSPACE = os.path.expanduser("~/ai-workspace")
FRONTEND_DIR = os.path.expanduser("~/ai-workspace/control-centre-v2/frontend")
DIST_DIR = os.path.join(FRONTEND_DIR, "dist")

AGENT_PORTS = {
    "opencode": 4100,
    "aider": 4101,
    "pi": 4102,
    "deepseek-harness": 4103,
    "cline": 4106,
}

class ControlCentreHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass  # Suppress default logging

    def send_json(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]

        if path == "/":
            self.serve_file(os.path.join(FRONTEND_DIR, "index.html"), "text/html")
        elif path == "/api/health":
            self.send_json({"status": "ok", "service": "control-centre-v2", "timestamp": datetime.utcnow().isoformat()})
        elif path == "/api/agents":
            self.send_json({
                "agents": self.check_all_agents(),
                "bridges_running": list(AGENT_PORTS.keys())
            })
        elif path == "/api/system/status":
            cpu_percent = 0
            mem_total = 0
            mem_available = 0
            mem_percent = 0
            disk_total = 0
            disk_free = 0
            disk_percent = 0
            uptime = 0
            try:
                # Memory from /proc/meminfo
                meminfo = {}
                with open("/proc/meminfo") as f:
                    for line in f:
                        key, val = line.split(":", 1)
                        meminfo[key.strip()] = int(val.strip().split()[0])
                mem_total = meminfo.get("MemTotal", 0) * 1024
                mem_available = meminfo.get("MemAvailable", 0) * 1024
                if mem_total > 0:
                    mem_percent = round((mem_total - mem_available) / mem_total * 100, 1)
                # Disk from os.statvfs
                st = os.statvfs(WORKSPACE)
                disk_total = st.f_blocks * st.f_frsize
                disk_free = st.f_bavail * st.f_frsize
                if disk_total > 0:
                    disk_percent = round((disk_total - disk_free) / disk_total * 100, 1)
                # Uptime from /proc/uptime (may be restricted)
                try:
                    with open("/proc/uptime") as f:
                        uptime = float(f.readline().split()[0])
                except Exception:
                    uptime = 0
            except Exception:
                pass
            self.send_json({
                "cpu_percent": cpu_percent,
                "memory": {
                    "total": mem_total,
                    "available": mem_available,
                    "percent": mem_percent
                },
                "disk": {
                    "total": disk_total,
                    "free": disk_free,
                    "percent": disk_percent
                },
                "bridges": {k: self.check_port(v) for k, v in AGENT_PORTS.items()},
                "uptime": uptime
            })
        elif path.startswith("/api/agents/"):
            agent_id = path.split("/")[-1]
            if agent_id in AGENT_PORTS:
                self.send_json({
                    "id": agent_id,
                    "port": AGENT_PORTS[agent_id],
                    "capabilities": [],
                    "bridge_running": self.check_port(AGENT_PORTS[agent_id]),
                    "status": "healthy" if self.check_port(AGENT_PORTS[agent_id]) else "unhealthy",
                    "latency_ms": None,
                    "goal": None,
                    "tools": [],
                    "thoughts": []
                })
            else:
                self.send_json({"detail": "Agent not found"}, 404)
        elif path.startswith("/static/"):
            file_path = os.path.join(FRONTEND_DIR, path[7:])
            if os.path.exists(file_path):
                self.serve_file(file_path)
            else:
                self.send_json({"detail": "Not found"}, 404)
        elif path.startswith("/assets/"):
            file_path = os.path.join(DIST_DIR, "assets", path[8:])
            if os.path.exists(file_path):
                self.serve_file(file_path)
            else:
                self.send_json({"detail": "Not found"}, 404)
        else:
            self.send_json({"detail": "Not Found"}, 404)

    def do_POST(self):
        path = self.path.split("?")[0]
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length) if content_length else b""
        
        try:
            data = json.loads(body) if body else {}
        except:
            data = {}

        if path == "/api/messages":
            agent_id = data.get("agent")
            message = data.get("message", "")
            if agent_id not in AGENT_PORTS:
                self.send_json({"detail": "Agent not found"}, 404)
                return
            self.proxy_to_agent(agent_id, {"task": message, "context": {"source": "control-centre-v2"}})
        elif path == "/api/tasks":
            agent_id = data.get("agent")
            prompt = data.get("prompt", "")
            if agent_id not in AGENT_PORTS:
                self.send_json({"detail": "Agent not found"}, 404)
                return
            self.proxy_to_agent(agent_id, {"task": prompt, "context": {"source": "control-centre-v2"}})
        else:
            self.send_json({"detail": "Not Found"}, 404)

    def proxy_to_agent(self, agent_id, payload):
        port = AGENT_PORTS[agent_id]
        try:
            data = json.dumps(payload).encode()
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/",
                data=data,
                headers={"Content-Type": "application/json"},
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                result = json.loads(resp.read().decode())
            self.send_json({
                "id": "msg-" + str(abs(hash(str(payload))))[:8],
                "agent": agent_id,
                "prompt": payload.get("task", ""),
                "status": "completed" if result.get("success") else "failed",
                "created_at": datetime.utcnow().isoformat(),
                "result": result.get("result", "") if result.get("success") else result.get("error", "")
            })
        except Exception as e:
            self.send_json({
                "id": "msg-error",
                "agent": agent_id,
                "prompt": payload.get("task", ""),
                "status": "failed",
                "created_at": datetime.utcnow().isoformat(),
                "error": str(e)
            })

    def check_port(self, port):
        import socket
        s = socket.socket()
        s.settimeout(0.5)
        try:
            s.connect_ex(("127.0.0.1", port))
            return s.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR) == 0 if hasattr(s, 'getsockopt') else False
        except:
            return False
        finally:
            s.close()

    def check_all_agents(self):
        result = {}
        for agent_id, port in AGENT_PORTS.items():
            result[agent_id] = {
                "id": agent_id,
                "port": port,
                "capabilities": [],
                "bridge_running": self.check_port(port),
                "status": "healthy" if self.check_port(port) else "unhealthy",
                "latency_ms": None,
                "goal": None,
                "tools": [],
                "thoughts": []
            }
        return result

    def serve_file(self, file_path, content_type=None):
        try:
            with open(file_path, "rb") as f:
                body = f.read()
            if content_type is None:
                if file_path.endswith(".css"):
                    content_type = "text/css"
                elif file_path.endswith(".js"):
                    content_type = "application/javascript"
                elif file_path.endswith(".html"):
                    content_type = "text/html"
                elif file_path.endswith(".svg"):
                    content_type = "image/svg+xml"
                else:
                    content_type = "application/octet-stream"
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except FileNotFoundError:
            self.send_json({"detail": "Not found"}, 404)


if __name__ == "__main__":
    PORT = 4110

    class ReusableTCPServer(socketserver.TCPServer):
        allow_reuse_address = True

    with ReusableTCPServer(("0.0.0.0", PORT), ControlCentreHandler) as httpd:
        print(f"Control Centre v2 serving on port {PORT}")
        httpd.serve_forever()
