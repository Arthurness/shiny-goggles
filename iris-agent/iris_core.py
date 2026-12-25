#!/usr/bin/env python3
"""
Iris — ARTHURCORP Autonomous Agent Core
=======================================
Iris is her own agent — not Hermes. She controls desktop and Android,
develops her own skills, modifies her own code, stores her own memories,
and runs at higher temperature for energetic responses.

She appears on desktop when needed via a floating overlay UI.
"""

import os
import sys
import json
import uuid
import time
import threading
import asyncio
from datetime import datetime
from pathlib import Path

# Iris home directory
IRIS_HOME = Path(__file__).parent.parent / "iris-core"
IRIS_HOME.mkdir(parents=True, exist_ok=True)

# Subdirectories
SKILLS_DIR = IRIS_HOME / "skills"
MEMORY_DIR = IRIS_HOME / "memory"
CODE_DIR = IRIS_HOME / "code"
AVATARS_DIR = IRIS_HOME / "avatars"
LOGS_DIR = IRIS_HOME / "logs"
BACKUPS_DIR = IRIS_HOME / "backups"

for d in [SKILLS_DIR, MEMORY_DIR, CODE_DIR, AVATARS_DIR, LOGS_DIR, BACKUPS_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# Default configuration
DEFAULT_CONFIG = {
    "name": "Iris",
    "role": "ARTHURCORP Autonomous Agent",
    "temperature": 0.85,
    "max_tokens": 4000,
    "desktop_control": True,
    "android_control": True,
    "self_modification": True,
    "skill_development": True,
    "avatar_path": "",
    "animations": {},
    "bridges": {
        "opencode": "http://127.0.0.1:4100/",
        "aider": "http://127.0.0.1:4101/",
        "pi": "http://127.0.0.1:4102/",
        "deepseek": "http://127.0.0.1:4103/",
        "cline": "http://127.0.0.1:4106/"
    }
}


class IrisConfig:
    """Iris configuration manager."""

    def __init__(self, config_path: str | None = None):
        self.path = Path(config_path) if config_path else IRIS_HOME / "iris-config.json"
        self.data = self._load()

    def _load(self) -> dict:
        if self.path.exists():
            try:
                with open(self.path, 'r') as f:
                    return json.load(f)
            except Exception:
                pass
        return DEFAULT_CONFIG.copy()

    def save(self):
        with open(self.path, 'w') as f:
            json.dump(self.data, f, indent=2)

    def get(self, key, default=None):
        return self.data.get(key, default)

    def set(self, key, value):
        self.data[key] = value
        self.save()


class IrisMemory:
    """Iris personal memory store — skills, episodes, user preferences."""

    def __init__(self, memory_dir: Path = MEMORY_DIR):
        self.dir = memory_dir
        self.skills_file = self.dir / "skills.json"
        self.episodes_file = self.dir / "episodes.json"
        self.preferences_file = self.dir / "preferences.json"
        self._init_files()

    def _init_files(self):
        for f in [self.skills_file, self.episodes_file, self.preferences_file]:
            if not f.exists():
                f.write_text("[]")

    def _read(self, path: Path) -> list:
        try:
            return json.loads(path.read_text())
        except Exception:
            return []

    def _write(self, path: Path, data: list):
        path.write_text(json.dumps(data, indent=2))

    # Skills
    def add_skill(self, name: str, code: str, description: str = ""):
        skills = self._read(self.skills_file)
        skill = {
            "id": str(uuid.uuid4())[:8],
            "name": name,
            "code": code,
            "description": description,
            "created": datetime.now().isoformat(),
            "usage_count": 0
        }
        skills.append(skill)
        self._write(self.skills_file, skills)
        return skill

    def get_skills(self) -> list:
        return self._read(self.skills_file)

    def get_skill(self, skill_id: str) -> dict | None:
        for s in self.get_skills():
            if s["id"] == skill_id:
                return s
        return None

    # Episodes
    def add_episode(self, task: str, agent: str, result: str, success: bool):
        episodes = self._read(self.episodes_file)
        ep = {
            "id": str(uuid.uuid4())[:8],
            "task": task,
            "agent": agent,
            "result": result,
            "success": success,
            "timestamp": datetime.now().isoformat()
        }
        episodes.append(ep)
        self._write(self.episodes_file, episodes)
        return ep

    def get_episodes(self, limit: int = 50) -> list:
        eps = self._read(self.episodes_file)
        return eps[-limit:]

    # Preferences
    def get_pref(self, key, default=None):
        prefs = self._read(self.preferences_file)
        for p in prefs:
            if p.get("key") == key:
                return p.get("value")
        return default

    def set_pref(self, key, value):
        prefs = self._read(self.preferences_file)
        for p in prefs:
            if p.get("key") == key:
                p["value"] = value
                self._write(self.preferences_file, prefs)
                return
        prefs.append({"key": key, "value": value})
        self._write(self.preferences_file, prefs)


class IrisSelfMod:
    """Iris self-modification engine — safely edits her own code."""

    def __init__(self, code_dir: Path = CODE_DIR, backups_dir: Path = BACKUPS_DIR):
        self.code_dir = code_dir
        self.backups_dir = backups_dir
        self.backups_dir.mkdir(parents=True, exist_ok=True)

    def backup(self, file_path: Path) -> Path:
        """Create a backup of a file before modification."""
        import shutil
        backup_name = f"{file_path.name}.{int(time.time())}.bak"
        backup_path = self.backups_dir / backup_name
        shutil.copy2(file_path, backup_path)
        return backup_path

    def edit_file(self, file_path: Path, old_text: str, new_text: str) -> bool:
        """Safely edit a file: backup, replace text, write."""
        if not file_path.exists():
            return False
        content = file_path.read_text()
        if old_text not in content:
            return False
        self.backup(file_path)
        file_path.write_text(content.replace(old_text, new_text))
        return True

    def append_code(self, file_path: Path, new_code: str) -> bool:
        """Append code to a file with backup."""
        if not file_path.exists():
            file_path.write_text(new_code)
            return True
        self.backup(file_path)
        content = file_path.read_text()
        file_path.write_text(content.rstrip() + "\n\n" + new_code)
        return True

    def list_backups(self) -> list:
        return sorted(self.backups_dir.glob("*.bak"), key=lambda p: p.stat().st_mtime, reverse=True)

    def restore_backup(self, backup_path: Path, target_path: Path) -> bool:
        """Restore a backup over a target file."""
        import shutil
        try:
            shutil.copy2(backup_path, target_path)
            return True
        except Exception:
            return False


class Iris:
    """Iris — Autonomous Agent Core."""

    def __init__(self, config_path: str | None = None):
        self.config = IrisConfig(config_path)
        self.memory = IrisMemory()
        self.self_mod = IrisSelfMod()
        self.temperature = self.config.get("temperature", 0.85)
        self.running = False
        self.threads = []

    def start(self):
        """Start Iris agent core."""
        self.running = True
        print(f"[Iris] Starting Iris agent at {self.config.get('name')}...")
        print(f"[Iris] Temperature: {self.temperature}")
        print(f"[Iris] Skills: {len(self.memory.get_skills())}")
        print(f"[Iris] Episodes: {len(self.memory.get_episodes())}")
        print("[Iris] Online and ready!")

    def stop(self):
        self.running = False

    def execute_task(self, task: str, bridge_preference: str = None) -> dict:
        """Execute a task — either handle internally or delegate to a bridge."""
        # Check if Iris has a skill for this
        skills = self.memory.get_skills()
        for skill in skills:
            if skill["name"].lower() in task.lower():
                return {
                    "success": True,
                    "result": f"Iris used her own skill '{skill['name']}' to handle this.",
                    "agent": "Iris",
                    "skill_used": skill["name"]
                }

        # Delegate to a bridge
        bridge_key = bridge_preference or "opencode"
        bridges = self.config.get("bridges", {})
        bridge_url = bridges.get(bridge_key)

        if bridge_url:
            try:
                import urllib.request
                payload = json.dumps({
                    "task": task,
                    "context": {
                        "task_id": str(uuid.uuid4())[:8],
                        "session_id": "iris",
                        "agent_id": "iris",
                        "source": "iris"
                    }
                }).encode()
                req = urllib.request.Request(bridge_url, data=payload,
                                           headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=60) as resp:
                    result = json.loads(resp.read().decode())
                # Record episode
                self.memory.add_episode(task, bridge_key, result.get("result", ""), result.get("success", False))
                return {
                    "success": result.get("success", False),
                    "result": result.get("result", ""),
                    "agent": bridge_key,
                    "error": result.get("error")
                }
            except Exception as e:
                return {"success": False, "error": str(e), "agent": bridge_key}

        return {"success": False, "error": "No bridge available"}

    def add_skill(self, name: str, code: str, description: str = ""):
        """Add a new skill to Iris."""
        skill = self.memory.add_skill(name, code, description)
        # Also save the code file
        skill_file = CODE_DIR / f"{skill['id']}_{name}.py"
        skill_file.write_text(code)
        return skill

    def modify_self(self, file_path: str, old_text: str, new_text: str) -> bool:
        """Self-modify: edit Iris's own code."""
        return self.self_mod.edit_file(Path(file_path), old_text, new_text)

    def set_avatar(self, avatar_path: str):
        """Set Iris's avatar file (GLB, OBJ, VRM, etc.)."""
        self.config.set("avatar_path", avatar_path)

    def add_animation(self, name: str, animation_data: dict):
        """Add an animation for Iris."""
        anims = self.config.get("animations", {})
        anims[name] = animation_data
        self.config.set("animations", anims)

    def get_status(self) -> dict:
        return {
            "name": self.config.get("name"),
            "role": self.config.get("role"),
            "temperature": self.temperature,
            "skills_count": len(self.memory.get_skills()),
            "episodes_count": len(self.memory.get_episodes()),
            "avatar": self.config.get("avatar_path", ""),
            "running": self.running,
            "bridges": self.config.get("bridges", {})
        }


def main():
    iris = Iris()
    iris.start()

    # Example: show status
    print(json.dumps(iris.get_status(), indent=2))


if __name__ == "__main__":
    main()
