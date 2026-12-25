#!/usr/bin/env python3
"""
Iris API Server — REST + WebSocket interface for Iris autonomous agent.
Runs on port 4111 by default.
"""

import os
import sys
import json
import uuid
import asyncio
from datetime import datetime
from pathlib import Path

# Add iris-agent to path
IRIS_AGENT_DIR = Path(__file__).parent
sys.path.insert(0, str(IRIS_AGENT_DIR))

try:
    from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
    from fastapi.responses import JSONResponse, FileResponse
    from fastapi.staticfiles import StaticFiles
    import uvicorn
    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False
    print("FastAPI not installed. Install with: pip install fastapi uvicorn")

from iris_core import Iris, IRIS_HOME, SKILLS_DIR, MEMORY_DIR, CODE_DIR, AVATARS_DIR
from iris_desktop_control import desktop
from iris_android_control import android


# Initialize Iris
iris = Iris()
iris.start()

# FastAPI app
app = FastAPI(title="Iris Agent API", version="1.0.0")

# Serve avatar files
AVATARS_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/avatars", StaticFiles(directory=str(AVATARS_DIR)), name="avatars")


# WebSocket connection manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                pass


manager = ConnectionManager()


@app.get("/")
async def root():
    return {
        "name": iris.config.get("name"),
        "role": iris.config.get("role"),
        "temperature": iris.temperature,
        "status": "online" if iris.running else "offline",
        "skills_count": len(iris.memory.get_skills()),
        "episodes_count": len(iris.memory.get_episodes()),
        "avatar": iris.config.get("avatar_path", ""),
        "bridges": iris.config.get("bridges", {})
    }


@app.get("/api/status")
async def get_status():
    return iris.get_status()


@app.post("/api/task")
async def execute_task(request: dict):
    """Execute a task — Iris delegates to bridges or handles internally."""
    task_text = request.get("task", "")
    bridge_preference = request.get("bridge", None)
    result = iris.execute_task(task_text, bridge_preference)
    return result


@app.get("/api/skills")
async def get_skills():
    return iris.memory.get_skills()


@app.post("/api/skills")
async def add_skill(request: dict):
    name = request.get("name", "")
    code = request.get("code", "")
    description = request.get("description", "")
    if not name or not code:
        raise HTTPException(status_code=400, detail="name and code required")
    skill = iris.add_skill(name, code, description)
    return skill


@app.get("/api/skills/{skill_id}")
async def get_skill(skill_id: str):
    skill = iris.memory.get_skill(skill_id)
    if not skill:
        raise HTTPException(status_code=404, detail="Skill not found")
    return skill


@app.get("/api/episodes")
async def get_episodes(limit: int = 50):
    return iris.memory.get_episodes(limit)


@app.get("/api/avatar")
async def get_avatar():
    return {"avatar_path": iris.config.get("avatar_path", "")}


@app.post("/api/avatar")
async def set_avatar(request: dict):
    path = request.get("path", "")
    iris.set_avatar(path)
    return {"avatar_path": iris.config.get("avatar_path", "")}


@app.post("/api/animation")
async def add_animation(request: dict):
    name = request.get("name", "")
    data = request.get("data", {})
    if not name:
        raise HTTPException(status_code=400, detail="name required")
    iris.add_animation(name, data)
    return {"animations": iris.config.get("animations", {})}


@app.get("/api/animations")
async def get_animations():
    return iris.config.get("animations", {})


@app.get("/api/desktop/screenshot")
async def desktop_screenshot(path: str = None):
    saved = desktop.screenshot(save_path=path)
    return {"saved_path": saved}


@app.get("/api/desktop/window")
async def get_active_window():
    return desktop.get_active_window()


@app.get("/api/desktop/windows")
async def list_windows():
    return desktop.list_windows()


@app.post("/api/desktop/click")
async def desktop_click(request: dict):
    x = request.get("x")
    y = request.get("y")
    button = request.get("button", "left")
    desktop.click(x=x, y=y, button=button)
    return {"success": True}


@app.post("/api/desktop/type")
async def desktop_type(request: dict):
    text = request.get("text", "")
    desktop.typewrite(text)
    return {"success": True}


@app.post("/api/desktop/press")
async def desktop_press(request: dict):
    key = request.get("key", "")
    desktop.press_key(key)
    return {"success": True}


@app.get("/api/android/devices")
async def android_devices():
    return android.devices()


@app.post("/api/android/tap")
async def android_tap(request: dict):
    x = request.get("x")
    y = request.get("y")
    android.tap(x, y)
    return {"success": True}


@app.post("/api/android/type")
async def android_type(request: dict):
    text = request.get("text", "")
    android.type_text(text)
    return {"success": True}


@app.get("/api/android/screenshot")
async def android_screenshot(path: str = "/tmp/iris_android_screenshot.png"):
    saved = android.screenshot(save_path=path)
    return {"saved_path": saved}


@app.websocket("/api/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_json()
            task_text = data.get("task", "")
            bridge = data.get("bridge", None)
            result = iris.execute_task(task_text, bridge)
            await websocket.send_json(result)
    except WebSocketDisconnect:
        manager.disconnect(websocket)


if __name__ == "__main__":
    if HAS_FASTAPI:
        uvicorn.run(app, host="0.0.0.0", port=4111)
    else:
        print("FastAPI not available. Install: pip install fastapi uvicorn")
