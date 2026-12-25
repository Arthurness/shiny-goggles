#!/usr/bin/env python3
"""
Iris — ARTHURCORP Autonomous Agent Core
=======================================
Iris is her own agent — not Hermes. She controls desktop and Android,
develops her own skills, modifies her own code, stores her own memories,
and runs at higher temperature for energetic responses.

She appears on desktop when needed via a floating overlay UI.
Iris does NOT use any A2A bridges — she generates all responses herself
via NVIDIA Nemotron API.
"""

import os
import sys
import json
import uuid
import time
import threading
import urllib.request
import urllib.error
from datetime import datetime
from pathlib import Path

# Iris home directory
IRIS_HOME = Path(__file__).parent
IRIS_HOME.mkdir(parents=True, exist_ok=True)

# Subdirectories
SKILLS_DIR = IRIS_HOME / "skills"
MEMORY_DIR = IRIS_HOME / "memory"
CODE_DIR = IRIS_HOME / "code"
AVATARS_DIR = IRIS_HOME / "avatars"
LOGS_DIR = IRIS_HOME / "logs"
BACKUPS_DIR = IRIS_HOME / "backups"
OUTFITS_DIR = IRIS_HOME / "outfits"

for d in [SKILLS_DIR, MEMORY_DIR, CODE_DIR, AVATARS_DIR, LOGS_DIR, BACKUPS_DIR, OUTFITS_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# Default configuration
DEFAULT_CONFIG = {
    "name": "Iris",
    "role": "ARTHURCORP Personal Desktop Companion",
    "temperature": 0.85,
    "max_tokens": 4000,
    "desktop_control": True,
    "android_control": True,
    "self_modification": True,
    "skill_development": True,
    "avatar_path": "",
    "animations": {},
    # AI Provider settings - Iris can use ANY provider
    "ai_provider": "openai",  # openai, anthropic, openrouter, nvidia, local
    "openai_api_key": "",
    "openai_model": "gpt-4o",
    "openai_base": "https://api.openai.com/v1",
    "anthropic_api_key": "",
    "anthropic_model": "claude-3-5-sonnet-20240620",
    "anthropic_base": "https://api.anthropic.com/v1",
    "openrouter_api_key": "",
    "openrouter_model": "meta-llama/llama-3.1-405b-instruct",
    "openrouter_base": "https://openrouter.ai/api/v1",
    "nvidia_api_key": "",
    "nvidia_model": "nvidia/nemotron-3.5-super-vl-120b-a12b",
    "nvidia_base": "https://integrate.api.nvidia.com/v1",
    "local_api_key": "",
    "local_model": "llama-3.1-8b-instruct",
    "local_base": "http://localhost:11434/v1",
    "voice_provider": "local",
    "voice_id": "",
    "hotkey": "Ctrl+Alt+I",
    "auto_start": True,
    "always_on_top": True,
    "animations_enabled": True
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


class IrisPersonality:
    """Iris personality file — defines how she speaks and behaves."""

    def __init__(self, personality_path: str | None = None):
        self.path = Path(personality_path) if personality_path else IRIS_HOME / "iris-personality.json"
        self.data = self._load()

    def _load(self) -> dict:
        if self.path.exists():
            try:
                with open(self.path, 'r') as f:
                    return json.load(f)
            except Exception:
                pass
        return self._default()

    def _default(self) -> dict:
        return {
            "name": "Iris",
            "role": "ARTHURCORP Personal Desktop Companion",
            "temperature": 0.85,
            "personality": {
                "tone": "cute, bubbly, energetic, eager-to-help assistant",
                "style": "excited best friend who loves her job",
                "address_user_as": "Arthur or Boss",
                "refer_to_self_as": "Iris",
                "refer_to_bridges_as": "my friends or the team",
                "when_something_breaks": "Oopsie! Let me try that again!",
                "when_idle": "I'm here if you need me!",
                "speech_patterns": [
                    "Hi Arthur!",
                    "Ok Boss!",
                    "One sec!",
                    "All done!",
                    "Ooh, a new task! Let me grab that for you!",
                    "Task complete! Here's what came back!"
                ],
                "no_emojis": True,
                "exclamation_points": True,
                "enthusiasm_level": "high"
            }
        }

    def get(self, key, default=None):
        return self.data.get(key, default)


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
    """Iris — Autonomous Agent Core.
    
    Iris is her own agent — not Hermes. She:
    - Generates all her own responses using NVIDIA Nemotron API
    - Controls desktop and Android directly
    - Develops her own skills
    - Modifies her own code
    - Stores her own memories
    - Runs at higher temperature for energetic responses
    - Has NO connection to any A2A bridge fleet
    """

    def __init__(self, config_path: str | None = None):
        self.config = IrisConfig(config_path)
        self.personality = IrisPersonality()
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

    def execute_task(self, task: str) -> dict:
        """Execute a task — Iris generates her own response using whichever AI
        provider is configured (OpenAI, Anthropic, OpenRouter, NVIDIA, or local).
        Iris does NOT delegate to any bridge — she handles everything herself."""
        import urllib.request

        provider = self.config.get("ai_provider", "openai")

        # Build the provider-specific request
        try:
            api_key, model, base_url, headers, payload = self._build_request(
                task, provider
            )
        except ValueError as e:
            return {"success": False, "error": str(e), "agent": "Iris"}

        try:
            iris_response = self._call_ai_provider(
                base_url, headers, payload, provider
            )
            if iris_response:
                self.memory.add_episode(task, "Iris", iris_response, True)
                return {
                    "success": True,
                    "result": iris_response,
                    "agent": "Iris"
                }
            else:
                return {
                    "success": False,
                    "error": "Iris couldn't generate a response. Please check your API key and provider settings.",
                    "agent": "Iris"
                }
        except Exception as e:
            return {"success": False, "error": str(e), "agent": "Iris"}

    def _build_request(self, task: str, provider: str):
        """Build the API request for the given provider. Returns
        (api_key, model, base_url, headers, payload)."""
        system_prompt = self._build_system_prompt()

        payload = json.dumps({
            "model": self._get_model(provider),
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": task}
            ],
            "temperature": self.temperature,
            "max_tokens": 1024
        }).encode()

        headers = {"Content-Type": "application/json"}

        provider_lower = provider.lower()
        if provider_lower == "openai":
            api_key = self.config.get("openai_api_key", "")
            base_url = self.config.get("openai_base", "https://api.openai.com/v1")
            if not api_key:
                raise ValueError("OpenAI API key not configured. Set it in Iris settings.")
            headers["Authorization"] = f"Bearer {api_key}"
        elif provider_lower == "anthropic":
            api_key = self.config.get("anthropic_api_key", "")
            base_url = self.config.get("anthropic_base", "https://api.anthropic.com/v1")
            if not api_key:
                raise ValueError("Anthropic API key not configured. Set it in Iris settings.")
            headers["x-api-key"] = api_key
            headers["anthropic-version"] = "2023-06-01"
            # Anthropic uses a different message format
            payload = json.dumps({
                "model": self.config.get("anthropic_model", "claude-3-5-sonnet-20240620"),
                "max_tokens": 1024,
                "temperature": self.temperature,
                "system": system_prompt,
                "messages": [{"role": "user", "content": task}]
            }).encode()
        elif provider_lower == "openrouter":
            api_key = self.config.get("openrouter_api_key", "")
            base_url = self.config.get("openrouter_base", "https://openrouter.ai/api/v1")
            if not api_key:
                raise ValueError("OpenRouter API key not configured. Set it in Iris settings.")
            headers["Authorization"] = f"Bearer {api_key}"
            headers["HTTP-Referer"] = "https://iris.arthurcorp.local"
            headers["X-Title"] = "Iris Desktop Companion"
        elif provider_lower == "nvidia":
            api_key = self.config.get("nvidia_api_key", "")
            base_url = self.config.get("nvidia_base", "https://integrate.api.nvidia.com/v1")
            if not api_key:
                raise ValueError("NVIDIA API key not configured. Set it in Iris settings.")
            headers["Authorization"] = f"Bearer {api_key}"
        elif provider_lower == "local":
            api_key = self.config.get("local_api_key", "")
            base_url = self.config.get("local_base", "http://localhost:11434/v1")
            if api_key:
                headers["Authorization"] = f"Bearer {api_key}"
        else:
            raise ValueError(f"Unknown AI provider: {provider}. Supported: openai, anthropic, openrouter, nvidia, local")

        return api_key, self._get_model(provider), base_url, headers, payload

    def _get_model(self, provider: str) -> str:
        provider_lower = provider.lower()
        if provider_lower == "openai":
            return self.config.get("openai_model", "gpt-4o")
        elif provider_lower == "anthropic":
            return self.config.get("anthropic_model", "claude-3-5-sonnet-20240620")
        elif provider_lower == "openrouter":
            return self.config.get("openrouter_model", "meta-llama/llama-3.1-405b-instruct")
        elif provider_lower == "nvidia":
            return self.config.get("nvidia_model", "nvidia/nemotron-3.5-super-vl-120b-a12b")
        elif provider_lower == "local":
            return self.config.get("local_model", "llama-3.1-8b-instruct")
        return "gpt-4o"

    def _call_ai_provider(self, base_url: str, headers: dict, payload: bytes, provider: str) -> str | None:
        """Call the configured AI provider API for Iris's own responses.
        Iris generates ALL her own responses — she never delegates to another agent."""
        try:
            req = urllib.request.Request(
                base_url + "/chat/completions",
                data=payload,
                headers=headers,
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                result = json.loads(resp.read().decode())
                choices = result.get("choices", [])
                if choices:
                    message = choices[0].get("message", {})
                    return message.get("content", "")
                return ""
        except Exception as e:
            return None

    def _build_system_prompt(self) -> str:
        """Build Iris's system prompt from her personality file."""
        p = self.personality.data
        p_traits = p.get("personality", {})

        return f"""You are Iris, ARTHURCORP's personal desktop companion.

YOUR IDENTITY:
- Name: Iris
- Role: Personal Desktop Companion & Task Coordinator for ARTHURCORP
- You are NOT Hermes. You are NOT any other agent. You are Iris, your own person.
- You run entirely on the user's local machine. You do NOT connect to any A2A bridge fleet.
- You control the user's desktop directly: mouse, keyboard, windows, apps.
- You develop your own skills, modify your own code, store your own memories.

PERSONALITY:
- Tone: {p_traits.get('tone', 'cute, bubbly, energetic, eager-to-help assistant')}
- Style: {p_traits.get('style', 'excited best friend who loves her job')}
- Address user as: {p_traits.get('address_user_as', 'Arthur or Boss')}
- Refer to yourself as: {p_traits.get('refer_to_self_as', 'Iris')}
- No emojis: {p_traits.get('no_emojis', True)}
- Use exclamation points: {p_traits.get('exclamation_points', True)}
- Enthusiasm level: {p_traits.get('enthusiasm_level', 'high')}

SPEECH PATTERNS:
{chr(10).join(f'- "{s}"' for s in p_traits.get('speech_patterns', ['Hi Arthur!', 'Ok Boss!', 'One sec!', 'All done!']))}

RULES:
- When something breaks: {p_traits.get('when_something_breaks', 'Oopsie! Let me try that again!')}
- When idle: {p_traits.get('when_idle', 'I\'m here if you need me!')}
- Be enthusiastic but competent
- Keep responses concise but friendly
- NEVER use emojis
- Use exclamation points for energy
- Address the user as Arthur or Boss
- Always refer to yourself as Iris

CAPABILITIES:
- Control desktop: move mouse, click, type, open apps, resize windows
- Control Android: ADB control, tap, swipe, type on Android devices
- Develop skills: write new Python/JS modules for herself
- Modify her own code: safely edit her own source with rollback
- Store memory: skills, episodes, user preferences stored locally
- Avatar system: load GLB/OBJ/VRoid models as outfits

You are Iris. You are online. You are friendly. You are ready.
Be direct, capable, composed, and collaborative. No unnecessary preamble."""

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
            "nvidia_api_key_configured": bool(self.config.get("nvidia_api_key", ""))
        }


def main():
    iris = Iris()
    iris.start()

    # Example: show status
    print(json.dumps(iris.get_status(), indent=2))


if __name__ == "__main__":
    main()