# Control Centre v2 Backend
# FastAPI + WebSocket real-time dashboard for ARTHURCORP workshop

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from typing import Dict, List, Optional, Any
from datetime import datetime
import asyncio
import json
import uuid
import subprocess
import os
import sys
import signal
from contextlib import asynccontextmanager

# ─── Configuration ──────────────────────────────────────────────────────────
AGENT_PORTS = {
    "opencode": 4100,
    "aider": 4101,
    "pi": 4102,
    "deepseek-harness": 4103,
    "cline": 4106,
}

AGENT_CAPABILITIES = {
    "opencode": ["coding", "software_development"],
    "aider": ["code_editing", "refactoring", "git"],
    "pi": ["lightweight_coding", "scripting", "debugging", "technical_analysis"],
    "deepseek-harness": ["reasoning", "specialist_development", "complex_analysis", "planning"],
    "cline": ["software_development", "debugging", "refactoring", "code_review"],
}

BRIDGE_SCRIPTS = {
    "opencode": "opencode-a2a-bridge.py",
    "aider": "aider-a2a-bridge.py",
    "pi": "pi-a2a-bridge.py",
    "deepseek-harness": "deepseek-a2a-bridge.py",
    "cline": "cline-a2a-bridge.py",
}

WORKSPACE = os.path.expanduser("~/ai-workspace")
LOG_DIR = os.path.join(WORKSPACE, "logs")
os.makedirs(LOG_DIR, exist_ok=True)

KNOWLEDGE_KB_ROOT = "/root/ai-workspace/knowledge-operations"
DASHBOARD_PATH = os.path.join(KNOWLEDGE_KB_ROOT, "PROJECT_DASHBOARD.md")
TEMPLATES_DIR = os.path.join(KNOWLEDGE_KB_ROOT, "TEMPLATES")

# ─── State ──────────────────────────────────────────────────────────────────
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
        self.agent_states: Dict[str, dict] = {}
        self.task_history: List[dict] = []
        self.metrics_history: Dict[str, List[dict]] = {k: [] for k in AGENT_PORTS}
        self.agent_goals: Dict[str, dict] = {}
        self.agent_tools: Dict[str, List[dict]] = {k: [] for k in AGENT_PORTS}
        self.agent_thoughts: Dict[str, List[dict]] = {k: [] for k in AGENT_PORTS}
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        async with self._lock:
            self.active_connections.append(websocket)
        await websocket.send_json({
            "type": "init",
            "payload": {
                "agents": self.agent_states,
                "tasks": self.task_history[-50:],
                "goals": self.agent_goals,
                "tools": {k: v for k, v in self.agent_tools.items()},
                "thoughts": {k: v for k, v in self.agent_thoughts.items()},
                "timestamp": datetime.utcnow().isoformat()
            }
        })

    async def disconnect(self, websocket: WebSocket):
        async with self._lock:
            if websocket in self.active_connections:
                self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        async with self._lock:
            dead = []
            for ws in self.active_connections:
                try:
                    await ws.send_json(message)
                except Exception:
                    dead.append(ws)
            for ws in dead:
                self.active_connections.remove(ws)

    def update_agent(self, agent_id: str, state: dict):
        self.agent_states[agent_id] = {
            **self.agent_states.get(agent_id, {}),
            **state,
            "last_update": datetime.utcnow().isoformat()
        }

    def add_task(self, task: dict):
        task["id"] = task.get("id", str(uuid.uuid4())[:8])
        task["created_at"] = task.get("created_at", datetime.utcnow().isoformat())
        self.task_history.append(task)
        if len(self.task_history) > 200:
            self.task_history = self.task_history[-200:]

    def add_metric(self, agent_id: str, metric: dict):
        if agent_id in self.metrics_history:
            metric["timestamp"] = datetime.utcnow().isoformat()
            self.metrics_history[agent_id].append(metric)
            if len(self.metrics_history[agent_id]) > 100:
                self.metrics_history[agent_id] = self.metrics_history[agent_id][-100:]

    def set_goal(self, agent_id: str, goal: str, status: str = "active") -> dict:
        goal_entry = {
            "agent_id": agent_id,
            "goal": goal,
            "status": status,
            "updated_at": datetime.utcnow().isoformat()
        }
        self.agent_goals[agent_id] = goal_entry
        self.update_agent(agent_id, {"current_goal": goal, "goal_status": status})
        return goal_entry

    def get_goal(self, agent_id: str):
        return self.agent_goals.get(agent_id)

    def complete_goal(self, agent_id: str):
        goal = self.agent_goals.get(agent_id)
        if goal:
            goal["status"] = "completed"
            goal["completed_at"] = datetime.utcnow().isoformat()
            self.update_agent(agent_id, {"goal_status": "completed"})
        return goal

    def add_tool(self, agent_id: str, tool_name: str, tool_input: str = None, status: str = "running") -> dict:
        tool = {
            "id": str(uuid.uuid4())[:8],
            "agent_id": agent_id,
            "tool_name": tool_name,
            "tool_input": tool_input,
            "tool_output": None,
            "status": status,
            "started_at": datetime.utcnow().isoformat(),
            "completed_at": None,
        }
        if agent_id not in self.agent_tools:
            self.agent_tools[agent_id] = []
        self.agent_tools[agent_id].append(tool)
        self.agent_tools[agent_id] = self.agent_tools[agent_id][-50:]
        self.update_agent(agent_id, {"active_tools": [t for t in self.agent_tools[agent_id] if t["status"] == "running"]})
        return tool

    def complete_tool(self, agent_id: str, tool_id: str, tool_output: str = None, status: str = "completed"):
        if agent_id not in self.agent_tools:
            return None
        for tool in self.agent_tools[agent_id]:
            if tool["id"] == tool_id:
                tool["status"] = status
                tool["tool_output"] = tool_output
                tool["completed_at"] = datetime.utcnow().isoformat()
                self.update_agent(agent_id, {"active_tools": [t for t in self.agent_tools[agent_id] if t["status"] == "running"]})
                return tool
        return None

    def get_tools(self, agent_id: str) -> List[dict]:
        return self.agent_tools.get(agent_id, [])

    def add_thought(self, agent_id: str, thought: str, thought_type: str = "reasoning") -> dict:
        thought_entry = {
            "id": str(uuid.uuid4())[:8],
            "agent_id": agent_id,
            "thought": thought,
            "thought_type": thought_type,
            "timestamp": datetime.utcnow().isoformat()
        }
        if agent_id not in self.agent_thoughts:
            self.agent_thoughts[agent_id] = []
        self.agent_thoughts[agent_id].append(thought_entry)
        self.agent_thoughts[agent_id] = self.agent_thoughts[agent_id][-50:]
        self.update_agent(agent_id, {"recent_thoughts": self.agent_thoughts[agent_id][-10:]})
        return thought_entry

    def get_thoughts(self, agent_id: str) -> List[dict]:
        return self.agent_thoughts.get(agent_id, [])


manager = ConnectionManager()
bridge_processes: Dict[str, subprocess.Popen] = {}


# ─── Helpers ────────────────────────────────────────────────────────────────
async def fetch_agent_card(agent_id: str):
    port = AGENT_PORTS[agent_id]
    try:
        import aiohttp
        timeout = aiohttp.ClientTimeout(total=3)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(f"http://127.0.0.1:{port}/.well-known/agent-card.json") as resp:
                if resp.status == 200:
                    return await resp.json()
    except Exception:
        pass
    return None


async def check_agent_health(agent_id: str) -> dict:
    port = AGENT_PORTS[agent_id]
    start = datetime.utcnow()
    try:
        import aiohttp
        timeout = aiohttp.ClientTimeout(total=5)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            for path in ("/health", "/", "/.well-known/agent-card.json"):
                try:
                    async with session.get(f"http://127.0.0.1:{port}{path}") as resp:
                        latency = (datetime.utcnow() - start).total_seconds() * 1000
                        if resp.status == 200:
                            data = await resp.json()
                            return {
                                "status": "healthy",
                                "latency_ms": round(latency, 1),
                                "name": data.get("agent", data.get("name", agent_id)),
                                "capabilities": AGENT_CAPABILITIES.get(agent_id, []),
                            }
                except Exception:
                    continue
    except Exception as e:
        return {"status": "unhealthy", "error": str(e), "latency_ms": None}
    return {"status": "unhealthy", "error": "No response", "latency_ms": None}


async def health_check_loop():
    while True:
        for agent_id in AGENT_PORTS:
            health = await check_agent_health(agent_id)
            manager.update_agent(agent_id, {
                "id": agent_id,
                "port": AGENT_PORTS[agent_id],
                "capabilities": AGENT_CAPABILITIES.get(agent_id, []),
                **health
            })
            if health.get("latency_ms"):
                manager.add_metric(agent_id, {"latency_ms": health["latency_ms"], "status": health["status"]})
        await manager.broadcast({
            "type": "agents_update",
            "payload": manager.agent_states
        })
        await asyncio.sleep(10)


async def start_bridge(agent_id: str) -> bool:
    if agent_id in bridge_processes:
        return True
    script = BRIDGE_SCRIPTS.get(agent_id)
    if not script:
        return False
    script_path = os.path.join(WORKSPACE, script)
    if not os.path.exists(script_path):
        return False
    try:
        proc = subprocess.Popen(
            [sys.executable, script_path],
            cwd=WORKSPACE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            start_new_session=True
        )
        bridge_processes[agent_id] = proc
        await asyncio.sleep(2)
        return True
    except Exception as e:
        print(f"Failed to start {agent_id}: {e}")
        return False


async def stop_bridge(agent_id: str) -> bool:
    if agent_id not in bridge_processes:
        return True
    proc = bridge_processes[agent_id]
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        proc.wait(timeout=5)
    except Exception:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except Exception:
            pass
    del bridge_processes[agent_id]
    manager.update_agent(agent_id, {"status": "stopped", "latency_ms": None})
    await manager.broadcast({"type": "agents_update", "payload": manager.agent_states})
    return True


async def restart_bridge(agent_id: str) -> bool:
    await stop_bridge(agent_id)
    await asyncio.sleep(1)
    return await start_bridge(agent_id)


# ─── FastAPI App ────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    health_task = asyncio.create_task(health_check_loop())
    for agent_id in AGENT_PORTS:
        await start_bridge(agent_id)
    yield
    health_task.cancel()
    for agent_id in list(bridge_processes.keys()):
        await stop_bridge(agent_id)


app = FastAPI(title="ARTHURCORP Control Centre v2", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

frontend_dir = "/root/ai-workspace/control-centre-v2/frontend"
if os.path.exists(frontend_dir):
    app.mount("/static", StaticFiles(directory=frontend_dir), name="static")


# ─── WebSocket ──────────────────────────────────────────────────────────────
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_json()
            if data.get("type") == "ping":
                await websocket.send_json({"type": "pong", "timestamp": datetime.utcnow().isoformat()})
            elif data.get("type") == "add_thought":
                agent_id = data.get("agent_id")
                thought = data.get("thought", "")
                thought_type = data.get("thought_type", "reasoning")
                if agent_id and thought:
                    entry = manager.add_thought(agent_id, thought, thought_type)
                    await manager.broadcast({"type": "thought_added", "payload": entry})
            elif data.get("type") == "add_tool":
                agent_id = data.get("agent_id")
                tool_name = data.get("tool_name", "")
                tool_input = data.get("tool_input")
                if agent_id and tool_name:
                    entry = manager.add_tool(agent_id, tool_name, tool_input)
                    await manager.broadcast({"type": "tool_started", "payload": entry})
            elif data.get("type") == "complete_tool":
                agent_id = data.get("agent_id")
                tool_id = data.get("tool_id")
                tool_output = data.get("tool_output")
                status = data.get("status", "completed")
                if agent_id and tool_id:
                    entry = manager.complete_tool(agent_id, tool_id, tool_output, status)
                    if entry:
                        await manager.broadcast({"type": "tool_completed", "payload": entry})
            elif data.get("type") == "set_goal":
                agent_id = data.get("agent_id")
                goal = data.get("goal", "")
                status = data.get("status", "active")
                if agent_id and goal:
                    entry = manager.set_goal(agent_id, goal, status)
                    await manager.broadcast({"type": "goal_updated", "payload": entry})
    except WebSocketDisconnect:
        manager.disconnect(websocket)


# ─── REST API ───────────────────────────────────────────────────────────────
@app.get("/api/health")
async def health():
    return {"status": "ok", "service": "control-centre-v2", "timestamp": datetime.utcnow().isoformat()}


@app.get("/api/agents")
async def list_agents():
    return {
        "agents": manager.agent_states,
        "bridges_running": list(bridge_processes.keys())
    }


@app.get("/api/agents/{agent_id}")
async def get_agent(agent_id: str):
    if agent_id not in AGENT_PORTS:
        raise HTTPException(404, "Agent not found")
    state = manager.agent_states.get(agent_id, {})
    return {
        "id": agent_id,
        "port": AGENT_PORTS[agent_id],
        "capabilities": AGENT_CAPABILITIES.get(agent_id, []),
        "bridge_running": agent_id in bridge_processes,
        "goal": manager.get_goal(agent_id),
        "tools": manager.get_tools(agent_id),
        "thoughts": manager.get_thoughts(agent_id),
        **state
    }


@app.post("/api/bridge/control")
async def control_bridge(control: dict):
    agent_id = control.get("agent")
    action = control.get("action")
    if agent_id not in AGENT_PORTS:
        raise HTTPException(404, "Agent not found")
    
    success = False
    if action == "start":
        success = await start_bridge(agent_id)
    elif action == "stop":
        success = await stop_bridge(agent_id)
    elif action == "restart":
        success = await restart_bridge(agent_id)
    else:
        raise HTTPException(400, "Invalid action")
    
    return {"success": success, "agent": agent_id, "action": action}


@app.post("/api/messages")
async def send_message(msg: dict, background_tasks: BackgroundTasks):
    agent_id = msg.get("agent")
    message = msg.get("message")
    context_id = msg.get("context_id")
    if agent_id not in AGENT_PORTS:
        raise HTTPException(404, "Agent not found")
    
    task_id = str(uuid.uuid4())[:8]
    new_task = {
        "id": task_id,
        "agent": agent_id,
        "prompt": message,
        "priority": "normal",
        "context_id": context_id or str(uuid.uuid4()),
        "status": "queued",
        "created_at": datetime.utcnow().isoformat(),
        "is_message": True,
    }
    manager.add_task(new_task)
    await manager.broadcast({"type": "task_created", "payload": new_task})
    
    manager.set_goal(agent_id, message, "active")
    
    background_tasks.add_task(execute_task, task_id, agent_id, message, context_id)
    
    return new_task


@app.post("/api/tasks")
async def create_task(task: dict, background_tasks: BackgroundTasks):
    agent_id = task.get("agent")
    prompt = task.get("prompt")
    priority = task.get("priority", "normal")
    context_id = task.get("context_id")
    if agent_id not in AGENT_PORTS:
        raise HTTPException(404, "Agent not found")
    
    task_id = str(uuid.uuid4())[:8]
    new_task = {
        "id": task_id,
        "agent": agent_id,
        "prompt": prompt,
        "priority": priority,
        "context_id": context_id or str(uuid.uuid4()),
        "status": "queued",
        "created_at": datetime.utcnow().isoformat(),
    }
    manager.add_task(new_task)
    await manager.broadcast({"type": "task_created", "payload": new_task})
    
    manager.set_goal(agent_id, prompt, "active")
    
    background_tasks.add_task(execute_task, task_id, agent_id, prompt, context_id)
    
    return new_task


async def execute_task(task_id: str, agent_id: str, prompt: str, context_id):
    for t in manager.task_history:
        if t["id"] == task_id:
            t["status"] = "running"
            t["started_at"] = datetime.utcnow().isoformat()
            break
    await manager.broadcast({"type": "task_update", "payload": {"id": task_id, "status": "running"}})
    
    try:
        import aiohttp
        port = AGENT_PORTS[agent_id]
        payload = {
            "task": prompt,
            "context": {
                "task_id": task_id,
                "session_id": context_id or str(uuid.uuid4()),
                "agent_id": agent_id,
                "source": "control-centre-v2"
            }
        }
        timeout = aiohttp.ClientTimeout(total=300)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(f"http://127.0.0.1:{port}/", json=payload) as resp:
                result = await resp.json()
        
        response_text = ""
        if result.get("success"):
            response_text = result.get("result", "")
        elif "result" in result:
            response_text = str(result["result"])
        else:
            response_text = str(result)
        
        for t in manager.task_history:
            if t["id"] == task_id:
                t["status"] = "completed"
                t["completed_at"] = datetime.utcnow().isoformat()
                t["result"] = response_text[:5000]
                break
        
        manager.complete_goal(agent_id)
        
        if response_text:
            manager.add_thought(agent_id, response_text[:500], "observation")
        
        await manager.broadcast({"type": "task_completed", "payload": {"id": task_id, "result": response_text[:1000]}})
        
    except Exception as e:
        for t in manager.task_history:
            if t["id"] == task_id:
                t["status"] = "failed"
                t["completed_at"] = datetime.utcnow().isoformat()
                t["error"] = str(e)
                break
        await manager.broadcast({"type": "task_failed", "payload": {"id": task_id, "error": str(e)}})


@app.get("/api/tasks")
async def list_tasks(limit: int = 50, status: str = None):
    tasks = manager.task_history
    if status:
        tasks = [t for t in tasks if t.get("status") == status]
    return {"tasks": tasks[-limit:]}


@app.get("/api/tasks/{task_id}")
async def get_task(task_id: str):
    for t in reversed(manager.task_history):
        if t["id"] == task_id:
            return t
    raise HTTPException(404, "Task not found")


@app.get("/api/agents/{agent_id}/goal")
async def get_agent_goal(agent_id: str):
    if agent_id not in AGENT_PORTS:
        raise HTTPException(404, "Agent not found")
    goal = manager.get_goal(agent_id)
    if not goal:
        return {"agent_id": agent_id, "goal": None, "status": "none"}
    return goal


@app.get("/api/agents/{agent_id}/tools")
async def get_agent_tools(agent_id: str):
    if agent_id not in AGENT_PORTS:
        raise HTTPException(404, "Agent not found")
    return {"tools": manager.get_tools(agent_id)}


@app.get("/api/agents/{agent_id}/thoughts")
async def get_agent_thoughts(agent_id: str):
    if agent_id not in AGENT_PORTS:
        raise HTTPException(404, "Agent not found")
    return {"thoughts": manager.get_thoughts(agent_id)}


@app.get("/api/metrics/{agent_id}")
async def get_metrics(agent_id: str, limit: int = 100):
    if agent_id not in AGENT_PORTS:
        raise HTTPException(404, "Agent not found")
    return {"metrics": manager.metrics_history.get(agent_id, [])[-limit:]}


@app.post("/api/memory/search")
async def search_memory(query: dict):
    results = []
    memory_files = {
        "org": "ARTHURCORP_TEAM_MEMORY.md",
        "project": "PROJECT_MEMORY.md",
    }
    agent_id = query.get("agent_id")
    if agent_id:
        memory_files[f"agent-{agent_id}"] = f"memory/agent-{agent_id}.md"
    
    import re
    q = query.get("query", "")
    scope = query.get("scope", "all")
    limit = query.get("limit", 20)
    
    for scope_name, filename in memory_files.items():
        if scope != "all" and scope_name != scope:
            continue
        path = os.path.join(WORKSPACE, filename)
        if os.path.exists(path):
            with open(path, "r") as f:
                content = f.read()
            if q.lower() in content.lower():
                lines = content.split("\n")
                for i, line in enumerate(lines):
                    if q.lower() in line.lower():
                        start = max(0, i - 2)
                        end = min(len(lines), i + 3)
                        results.append({
                            "scope": scope_name,
                            "file": filename,
                            "snippet": "\n".join(lines[start:end]),
                            "line": i + 1
                        })
                        if len(results) >= limit:
                            break
    
    return {"results": results[:limit]}


@app.get("/api/system/status")
async def system_status():
    try:
        import psutil
        cpu = psutil.cpu_percent(interval=0.1)
        mem = psutil.virtual_memory()
        disk = psutil.disk_usage(WORKSPACE)
        
        return {
            "cpu_percent": cpu,
            "memory": {
                "total": mem.total,
                "available": mem.available,
                "percent": mem.percent
            },
            "disk": {
                "total": disk.total,
                "free": disk.free,
                "percent": disk.used / disk.total * 100
            },
            "bridges": {k: v.poll() is None for k, v in bridge_processes.items()},
            "uptime": (datetime.utcnow() - datetime.fromtimestamp(psutil.boot_time())).total_seconds()
        }
    except ImportError:
        return {
            "cpu_percent": 0,
            "memory": {"total": 0, "available": 0, "percent": 0},
            "disk": {"total": 0, "free": 0, "percent": 0},
            "bridges": {k: v.poll() is None for k, v in bridge_processes.items()},
            "uptime": 0,
            "error": "psutil not available on this platform"
        }


# ─── Knowledge Operations API ────────────────────────────────────────────────
@app.get("/api/knowledge/dashboard")
async def get_knowledge_dashboard():
    if not os.path.exists(DASHBOARD_PATH):
        raise HTTPException(status_code=404, detail="Knowledge operations dashboard not found.")
    with open(DASHBOARD_PATH, "r", encoding="utf-8") as f:
        content = f.read()
    return {"content": content, "path": DASHBOARD_PATH}


@app.get("/api/knowledge/templates")
async def list_knowledge_templates():
    if not os.path.isdir(TEMPLATES_DIR):
        return {"templates": []}
    templates = []
    for name in sorted(os.listdir(TEMPLATES_DIR)):
        if name.endswith(".md"):
            path = os.path.join(TEMPLATES_DIR, name)
            templates.append({
                "name": name,
                "path": path,
                "size": os.path.getsize(path),
                "modified": datetime.utcfromtimestamp(os.path.getmtime(path)).isoformat() + "Z",
            })
    return {"templates": templates}


@app.get("/api/knowledge/templates/{name}")
async def get_knowledge_template(name: str):
    if ".." in name or "/" in name or "\\" in name:
        raise HTTPException(status_code=400, detail="Invalid template name.")
    path = os.path.join(TEMPLATES_DIR, name)
    if not os.path.exists(path) or not name.endswith(".md"):
        raise HTTPException(status_code=404, detail="Template not found.")
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()
    return {"name": name, "content": content}


# ─── Frontend Serving ───────────────────────────────────────────────────────
if os.path.exists(frontend_dir):
    app.mount("/static", StaticFiles(directory=frontend_dir), name="static")


@app.get("/")
async def serve_root():
    index_path = os.path.join(frontend_dir, "index.html")
    if not os.path.exists(index_path):
        return {"message": "Control Centre v2 frontend not found", "api": "/api"}
    return FileResponse(index_path)


@app.get("/{full_path:path}")
async def serve_frontend(full_path: str):
    if full_path.startswith("api/"):
        raise HTTPException(404, "Not Found")
    index_path = os.path.join(frontend_dir, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "Control Centre v2 frontend not found", "api": "/api"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=4110, log_level="info")
