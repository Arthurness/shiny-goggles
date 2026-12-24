#!/usr/bin/env python3
"""PROJECT ZERO memory service integration tests.

Starts the daemon, exercises all key API behaviours, then stops it.
Pure standard library. No external inference/API calls.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from typing import Any, Dict, Optional

HERE = os.path.dirname(os.path.abspath(__file__))
HOST = "127.0.0.1"
PORT = int(os.environ.get("MEMORY_SERVICE_TEST_PORT", "4105"))
BASE = f"http://{HOST}:{PORT}/api/v1"
START_SCRIPT = os.path.join(HERE, "start-memory-service.sh")
STOP_SCRIPT = os.path.join(HERE, "stop-memory-service.sh")


def request(method: str, path: str, body: Optional[Dict[str, Any]] = None, if_match: Optional[int] = None, timeout: float = 5.0):
    url = BASE + path
    data = None
    headers = {"Accept": "application/json"}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if if_match is not None:
        headers["If-Match"] = str(if_match)
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = resp.status
            raw = resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        status = e.code
        raw = e.read().decode("utf-8")
    try:
        payload = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        payload = {"raw": raw}
    return status, payload


def wait_health(timeout: float = 15.0) -> None:
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        try:
            status, payload = request("GET", "/health", timeout=1.0)
            if status == 200 and payload.get("status") == "healthy":
                return
            last = (status, payload)
        except Exception as e:
            last = str(e)
        time.sleep(0.2)
    raise AssertionError(f"Service did not become healthy: {last}")


def main() -> int:
    print("[test] Starting service...")
    subprocess.run([START_SCRIPT], check=True, cwd=HERE)
    wait_health()
    print("[test] Health check passed")

    try:
        # Health detail
        status, health = request("GET", "/health")
        assert status == 200, (status, health)
        assert health["service"] == "memory-service"
        assert health["database"] == "sqlite-wal"
        assert health["version"] == "1.0.0"

        # Create record
        title = "Integration test record " + uuid.uuid4().hex[:8]
        create_body = {
            "record_type": "agent_memory",
            "schema_version": "1.0",
            "org_id": "arthurcorp",
            "project_id": "project-zero",
            "agent_id": "opencode",
            "context_id": "test-context-" + uuid.uuid4().hex[:8],
            "title": title,
            "content": "This record validates CRUD, optimistic locking, versioning and full-text search.",
            "tags": ["project-zero", "test", "integration"],
            "source": "agent_discovery",
            "confidence": "confirmed",
            "created_by": "opencode",
        }
        status, created = request("POST", "/memory/records", create_body)
        assert status == 201, (status, created)
        record_id = created["record_id"]
        assert created["version"] == 1, created
        assert created["approval_status"] == "pending", created
        print(f"[test] Created record {record_id} v{created['version']}")

        # Read back
        status, fetched = request("GET", f"/memory/records/{record_id}")
        assert status == 200, (status, fetched)
        assert fetched["title"] == title
        assert fetched["version"] == 1
        assert fetched["tags"] == create_body["tags"]
        print("[test] Read-back passed")

        # Update with correct version
        update_body = {
            "content": "Updated content with new information about optimistic locking.",
            "tags": ["project-zero", "test", "updated"],
            "updated_by": "aider",
            "change_summary": "integration test update",
        }
        status, updated = request("PUT", f"/memory/records/{record_id}", update_body, if_match=1)
        assert status == 200, (status, updated)
        assert updated["version"] == 2, updated
        assert updated["content"] == update_body["content"]
        print("[test] Optimistic update passed (v1 -> v2)")

        # Stale write conflict
        stale_body = {"content": "Stale write should be rejected", "updated_by": "pi"}
        status, conflict = request("PUT", f"/memory/records/{record_id}", stale_body, if_match=1)
        assert status == 409, (status, conflict)
        assert conflict["error"] == "VERSION_CONFLICT", conflict
        assert conflict["details"]["current_version"] == 2, conflict
        print("[test] Stale-write conflict detection passed (409)")

        # Verify version still 2 after conflict
        status, after_conflict = request("GET", f"/memory/records/{record_id}")
        assert status == 200 and after_conflict["version"] == 2, after_conflict

        # Version history
        status, versions = request("GET", f"/memory/records/{record_id}/versions")
        assert status == 200, (status, versions)
        assert versions["total"] >= 2, versions
        assert any(v["version"] == 2 for v in versions["versions"]), versions
        print("[test] Version history passed")

        # Search
        status, search = request("GET", "/memory/search?q=" + urllib.parse.quote("optimistic") + "&limit=10")
        assert status == 200, (status, search)
        assert any(r["record_id"] == record_id for r in search["results"]), search
        print("[test] Full-text search passed")

        # Query/list with filters
        status, listing = request("GET", "/memory/records?project_id=project-zero&tag=updated&page=1&page_size=50")
        assert status == 200, (status, listing)
        assert any(r["record_id"] == record_id for r in listing["records"]), listing
        print("[test] Query filters passed")

        # Conflicts endpoint
        status, conflicts = request("GET", "/memory/conflicts")
        assert status == 200, (status, conflicts)
        assert any(c.get("record_id") == record_id for c in conflicts["conflicts"]), conflicts
        print("[test] Conflicts endpoint passed")

        # Approval workflow
        status, approved = request("POST", f"/memory/approvals/{record_id}", {
            "approval_status": "approved",
            "approved_by": "hermes",
            "notes": "Integration test approval",
        })
        assert status == 200, (status, approved)
        assert approved["approval_status"] == "approved"
        assert approved["status"] == "active"
        print("[test] Approval workflow passed")

        # Session endpoints
        context_id = "ctx-" + uuid.uuid4().hex[:8]
        status, session = request("POST", "/sessions", {
            "context_id": context_id,
            "agent_id": "opencode",
            "project_id": "project-zero",
            "title": "Integration test session",
        })
        assert status == 201, (status, session)
        status, session_read = request("GET", f"/sessions/{context_id}")
        assert status == 200, (status, session_read)
        assert session_read["context_id"] == context_id
        print("[test] Session endpoints passed")

        # Stats endpoint
        status, stats = request("GET", "/stats")
        assert status == 200, (status, stats)
        assert stats["records"]["total"] >= 1
        print("[test] Stats endpoint passed")

        # Validation error
        status, bad = request("POST", "/memory/records", {"record_type": "agent_memory"})
        assert status == 400, (status, bad)
        assert bad["error"] == "VALIDATION_ERROR", bad
        print("[test] Validation error handling passed")

        print("[test] ALL TESTS PASSED")
        return 0
    finally:
        print("[test] Stopping service...")
        subprocess.run([STOP_SCRIPT], check=True, cwd=HERE)
        print("[test] Service stopped")


if __name__ == "__main__":
    sys.exit(main())
