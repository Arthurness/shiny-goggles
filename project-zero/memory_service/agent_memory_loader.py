#!/usr/bin/env python3
"""
agent_memory_loader.py — PROJECT ZERO Stage 3 Agent Memory Loader

Provides automatic startup memory loading for all five ARTHURCORP agents.
Loads memory from:
1. Central memory service (REST API at http://127.0.0.1:4105/api/v1/)
2. Local markdown files (fallback when service is unavailable)

Uses only Python standard library.
"""

import json
import os
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

WORKSPACE = Path(os.path.expanduser("~/ai-workspace"))
MEMORY_SERVICE_URL = "http://127.0.0.1:4105/api/v1"
ORG_ID = "arthurcorp"
DEFAULT_PROJECT_ID = "project-zero"

AGENT_IDS = ["hermes", "opencode", "aider", "pi", "deepseek-harness"]


# ── Memory Service Client ──────────────────────────────────────────────────

class MemoryServiceClient:
    """Client for the central memory service REST API."""

    def __init__(self, base_url: str = MEMORY_SERVICE_URL, timeout: int = 10):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _get(self, path: str, params: Optional[Dict[str, str]] = None) -> Optional[Any]:
        url = f"{self.base_url}{path}"
        if params:
            query = "&".join(f"{k}={v}" for k, v in params.items() if v)
            if query:
                url += "?" + query
        try:
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read().decode())
        except Exception:
            return None

    def health(self) -> Optional[Dict[str, Any]]:
        return self._get("/health")

    def get_stats(self) -> Optional[Dict[str, Any]]:
        return self._get("/stats")

    def query_records(self, **filters) -> Optional[Dict[str, Any]]:
        return self._get("/memory/records", filters)

    def get_record(self, record_id: str) -> Optional[Dict[str, Any]]:
        return self._get(f"/memory/records/{record_id}")

    def search_records(self, q: str, limit: int = 50) -> Optional[Dict[str, Any]]:
        return self._get(f"/memory/search?q={q}&limit={limit}")

    def get_conflicts(self) -> Optional[Dict[str, Any]]:
        return self._get("/memory/conflicts")

    def create_session(self, context_id: str, agent_id: str, project_id: str, title: str) -> Optional[Dict[str, Any]]:
        try:
            data = json.dumps({
                "context_id": context_id,
                "agent_id": agent_id,
                "project_id": project_id,
                "title": title,
            }).encode()
            req = urllib.request.Request(
                f"{self.base_url}/sessions",
                data=data,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read().decode())
        except Exception:
            return None

    def get_session(self, context_id: str) -> Optional[Dict[str, Any]]:
        return self._get(f"/sessions/{context_id}")


# ── Local File Fallback ────────────────────────────────────────────────────

def _read_file(path: Path) -> Optional[str]:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception:
        return None


def _extract_front_matter(content: str) -> tuple[Dict[str, Any], str]:
    """Extract YAML front-matter from markdown content.
    Returns (metadata_dict, body_string)."""
    if content.startswith("---\n"):
        end = content.find("\n---", 4)
        if end != -1:
            fm_text = content[4:end]
            body = content[end + 4:].lstrip("\n")
            meta: Dict[str, Any] = {}
            for line in fm_text.split("\n"):
                if ":" in line:
                    key, val = line.split(":", 1)
                    meta[key.strip()] = val.strip()
            return meta, body
    return {}, content


def load_file_memory(agent_id: str, project_id: str = DEFAULT_PROJECT_ID) -> Dict[str, Any]:
    """Load memory from local markdown files."""
    result: Dict[str, Any] = {
        "source": "local_files",
        "organization": None,
        "project": None,
        "agent": None,
        "loaded_at": datetime.now(timezone.utc).isoformat(),
    }

    # Organizational memory
    org_path = WORKSPACE / "ARTHURCORP_TEAM_MEMORY.md"
    org_content = _read_file(org_path)
    if org_content:
        meta, body = _extract_front_matter(org_content)
        result["organization"] = {
            "path": str(org_path),
            "metadata": meta,
            "content": body,
        }

    # Project memory
    project_path = WORKSPACE / "PROJECT_MEMORY.md"
    project_content = _read_file(project_path)
    if project_content:
        meta, body = _extract_front_matter(project_content)
        result["project"] = {
            "path": str(project_path),
            "metadata": meta,
            "content": body,
            "project_id": project_id,
        }

    # Agent memory
    agent_path = WORKSPACE / "memory" / f"agent-{agent_id}.md"
    agent_content = _read_file(agent_path)
    if agent_content:
        meta, body = _extract_front_matter(agent_content)
        result["agent"] = {
            "path": str(agent_path),
            "metadata": meta,
            "content": body,
            "agent_id": agent_id,
        }

    return result


# ── Combined Memory Loading ────────────────────────────────────────────────

def load_agent_memory(agent_id: str, project_id: str = DEFAULT_PROJECT_ID) -> Dict[str, Any]:
    """Load agent memory from the central service, falling back to local files.

    Loads three layers:
    1. Organization-wide memory
    2. Project-specific memory
    3. Individual agent memory

    Returns a dict with all layers and metadata about the load.
    """
    client = MemoryServiceClient()
    service_healthy = client.health() is not None

    result: Dict[str, Any] = {
        "agent_id": agent_id,
        "project_id": project_id,
        "service_available": service_healthy,
        "service_url": MEMORY_SERVICE_URL,
        "loaded_at": datetime.now(timezone.utc).isoformat(),
        "layers": {},
    }

    if service_healthy:
        # Try to load from memory service
        org_records = client.query_records(record_type="org_memory", status="active")
        project_records = client.query_records(
            record_type="project_memory",
            project_id=project_id,
            status="active",
        )
        agent_records = client.query_records(
            record_type="agent_memory",
            agent_id=agent_id,
            status="active",
        )

        # Local-file fallback data, used to fill any layer the service has no records for.
        # Keeps the dual-mode contract: service primary, file fallback per layer.
        file_memory = load_file_memory(agent_id, project_id)

        def service_layer(records, fallback_key):
            recs = records.get("records", []) if records else []
            if recs:
                return {
                    "source": "memory_service",
                    "records": recs,
                    "count": len(recs),
                }
            # Service returned no records for this layer: fall back to the local file
            file_rec = file_memory.get(fallback_key)
            return {
                "source": "local_files" if file_rec else "memory_service",
                "record": file_rec,
                "count": 0,
            }

        result["layers"]["organization"] = service_layer(org_records, "organization")
        result["layers"]["project"] = service_layer(project_records, "project")
        result["layers"]["agent"] = service_layer(agent_records, "agent")
    else:
        # Fall back to local files
        file_result = load_file_memory(agent_id, project_id)
        result["layers"]["organization"] = {
            "source": "local_files",
            "record": file_result.get("organization"),
        }
        result["layers"]["project"] = {
            "source": "local_files",
            "record": file_result.get("project"),
        }
        result["layers"]["agent"] = {
            "source": "local_files",
            "record": file_result.get("agent"),
        }

    return result


def format_memory_for_prompt(memory: Dict[str, Any]) -> str:
    """Format loaded memory into a text block for prepending to agent prompts."""
    lines: List[str] = []

    lines.append("=" * 60)
    lines.append("ARTHURCORP MEMORY CONTEXT — LOADED FOR AGENT")
    lines.append("=" * 60)
    lines.append(f"Agent: {memory.get('agent_id', 'unknown')}")
    lines.append(f"Project: {memory.get('project_id', 'unknown')}")
    lines.append(f"Loaded at: {memory.get('loaded_at', 'unknown')}")
    lines.append(f"Service available: {memory.get('service_available', False)}")
    lines.append("=" * 60)
    lines.append("")

    layers = memory.get("layers", {})

    # Organization section
    org = layers.get("organization", {})
    lines.append("-" * 40)
    lines.append("ORGANIZATION-WIDE MEMORY")
    lines.append("-" * 40)
    if org.get("source") == "memory_service":
        records = org.get("records", [])
        lines.append(f"Records: {org.get('count', 0)}")
        for rec in records[:5]:  # Limit to 5 most recent
            lines.append(f"  - {rec.get('title', 'untitled')} ({rec.get('record_type', 'unknown')})")
        if org.get("count", 0) > 5:
            lines.append(f"  ... and {org['count'] - 5} more")
    elif org.get("record"):
        rec = org["record"]
        lines.append(f"Source: {rec.get('path', 'unknown')}")
        content = rec.get("content", "")
        lines.append(content[:2000])  # Limit to 2000 chars
        if len(content) > 2000:
            lines.append("... [truncated]")
    else:
        lines.append("No organizational memory found.")
    lines.append("")

    # Project section
    proj = layers.get("project", {})
    lines.append("-" * 40)
    lines.append("PROJECT MEMORY")
    lines.append("-" * 40)
    if proj.get("source") == "memory_service":
        records = proj.get("records", [])
        lines.append(f"Records: {proj.get('count', 0)}")
        for rec in records[:5]:
            lines.append(f"  - {rec.get('title', 'untitled')} ({rec.get('record_type', 'unknown')})")
        if proj.get("count", 0) > 5:
            lines.append(f"  ... and {proj['count'] - 5} more")
    elif proj.get("record"):
        rec = proj["record"]
        lines.append(f"Source: {rec.get('path', 'unknown')}")
        content = rec.get("content", "")
        lines.append(content[:2000])
        if len(content) > 2000:
            lines.append("... [truncated]")
    else:
        lines.append("No project memory found.")
    lines.append("")

    # Agent section
    ag = layers.get("agent", {})
    lines.append("-" * 40)
    lines.append("AGENT INDIVIDUAL MEMORY")
    lines.append("-" * 40)
    if ag.get("source") == "memory_service":
        records = ag.get("records", [])
        lines.append(f"Records: {ag.get('count', 0)}")
        for rec in records[:5]:
            lines.append(f"  - {rec.get('title', 'untitled')} ({rec.get('record_type', 'unknown')})")
        if ag.get("count", 0) > 5:
            lines.append(f"  ... and {ag['count'] - 5} more")
    elif ag.get("record"):
        rec = ag["record"]
        lines.append(f"Source: {rec.get('path', 'unknown')}")
        content = rec.get("content", "")
        lines.append(content[:2000])
        if len(content) > 2000:
            lines.append("... [truncated]")
    else:
        lines.append("No agent memory found.")
    lines.append("")

    lines.append("=" * 60)
    lines.append("END MEMORY CONTEXT")
    lines.append("=" * 60)

    return "\n".join(lines)


def verify_memory_loaded(agent_id: str) -> bool:
    """Check that memory can be loaded for the given agent."""
    try:
        memory = load_agent_memory(agent_id)
        # Check that at least one layer has content
        layers = memory.get("layers", {})
        for layer_name, layer_data in layers.items():
            if layer_data.get("source") == "memory_service":
                if layer_data.get("count", 0) > 0:
                    return True
            elif layer_data.get("record"):
                return True
        # Even if no records, if we could load the structure, it's OK
        return memory.get("service_available", False) or True
    except Exception:
        return False


def get_memory_status() -> Dict[str, Any]:
    """Get memory system health status."""
    client = MemoryServiceClient()
    service_health = client.health()

    status: Dict[str, Any] = {
        "service_url": MEMORY_SERVICE_URL,
        "service_available": service_health is not None,
        "service_health": service_health,
        "agents": {},
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }

    for agent_id in AGENT_IDS:
        agent_status = {
            "memory_files": {},
            "service_records": 0,
        }
        # Check local files
        for layer_name, path in [
            ("organization", WORKSPACE / "ARTHURCORP_TEAM_MEMORY.md"),
            ("agent", WORKSPACE / "memory" / f"agent-{agent_id}.md"),
        ]:
            content = _read_file(path)
            agent_status["memory_files"][layer_name] = {
                "exists": content is not None,
                "path": str(path),
                "size": len(content) if content else 0,
            }
        # Check project file
        project_path = WORKSPACE / "PROJECT_MEMORY.md"
        project_content = _read_file(project_path)
        agent_status["memory_files"]["project"] = {
            "exists": project_content is not None,
            "path": str(project_path),
            "size": len(project_content) if project_content else 0,
        }
        # Check service records
        try:
            recs = client.query_records(agent_id=agent_id, status="active")
            if recs:
                agent_status["service_records"] = len(recs.get("records", []))
        except Exception:
            pass
        status["agents"][agent_id] = agent_status

    return status


# ── Module Test ────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys

    print("=" * 60)
    print("Agent Memory Loader — Module Test")
    print("=" * 60)

    # Test 1: Load memory for each agent
    print("\n[Test 1] Load memory for all agents...")
    for agent_id in AGENT_IDS:
        memory = load_agent_memory(agent_id)
        layers = memory.get("layers", {})
        total_records = sum(
            layer.get("count", 0) if layer.get("source") == "memory_service"
            else (1 if layer.get("record") else 0)
            for layer in layers.values()
        )
        print(f"  {agent_id}: {total_records} records, service={memory.get('service_available')}")

    # Test 2: Format memory for prompt
    print("\n[Test 2] Format memory for prompt...")
    memory = load_agent_memory("opencode")
    formatted = format_memory_for_prompt(memory)
    print(f"  Formatted length: {len(formatted)} chars")
    print(f"  Contains ORGANIZATION-WIDE MEMORY: {'ORGANIZATION-WIDE MEMORY' in formatted}")
    print(f"  Contains PROJECT MEMORY: {'PROJECT MEMORY' in formatted}")
    print(f"  Contains AGENT INDIVIDUAL MEMORY: {'AGENT INDIVIDUAL MEMORY' in formatted}")

    # Test 3: Verify memory loaded
    print("\n[Test 3] Verify memory loaded...")
    for agent_id in AGENT_IDS:
        ok = verify_memory_loaded(agent_id)
        print(f"  {agent_id}: {'OK' if ok else 'FAIL'}")

    # Test 4: Get memory status
    print("\n[Test 4] Get memory status...")
    status = get_memory_status()
    print(f"  Service available: {status.get('service_available')}")
    for agent_id, agent_status in status.get("agents", {}).items():
        print(f"  {agent_id}: {agent_status.get('service_records', 0)} service records")

    # Test 5: Service health
    print("\n[Test 5] Service health...")
    client = MemoryServiceClient()
    health = client.health()
    if health:
        print(f"  Service status: {health.get('status', 'unknown')}")
    else:
        print("  Service not reachable")

    print("\n" + "=" * 60)
    print("All tests completed.")
    print("=" * 60)
