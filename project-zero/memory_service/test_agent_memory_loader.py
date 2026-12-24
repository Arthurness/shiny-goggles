#!/usr/bin/env python3
"""
test_agent_memory_loader.py — Test script for agent_memory_loader.py

Tests all functions of the agent memory loader module.
"""

import json
import sys
import os

# Add the memory_service directory to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from agent_memory_loader import (
    load_agent_memory,
    format_memory_for_prompt,
    verify_memory_loaded,
    get_memory_status,
    MemoryServiceClient,
    AGENT_IDS,
    WORKSPACE,
)

PASS = 0
FAIL = 0


def test(name: str, condition: bool, detail: str = ""):
    global PASS, FAIL
    if condition:
        PASS += 1
        print(f"  PASS: {name}")
    else:
        FAIL += 1
        print(f"  FAIL: {name} — {detail}")


def main():
    print("=" * 60)
    print("Agent Memory Loader — Test Suite")
    print("=" * 60)

    # ── Test 1: Load memory for all agents ──
    print("\n[Test Group 1] Load memory for all agents")
    for agent_id in AGENT_IDS:
        memory = load_agent_memory(agent_id)
        test(
            f"load_agent_memory('{agent_id}') returns dict",
            isinstance(memory, dict),
        )
        test(
            f"load_agent_memory('{agent_id}') has agent_id",
            memory.get("agent_id") == agent_id,
        )
        test(
            f"load_agent_memory('{agent_id}') has layers",
            "layers" in memory,
        )
        layers = memory.get("layers", {})
        for layer_name in ["organization", "project", "agent"]:
            test(
                f"load_agent_memory('{agent_id}') has {layer_name} layer",
                layer_name in layers,
            )

    # ── Test 2: Format memory for prompt ──
    print("\n[Test Group 2] Format memory for prompt")
    memory = load_agent_memory("opencode")
    formatted = format_memory_for_prompt(memory)
    test(
        "format_memory_for_prompt returns string",
        isinstance(formatted, str),
    )
    test(
        "format_memory_for_prompt is non-empty",
        len(formatted) > 0,
    )
    test(
        "format contains ORGANIZATION-WIDE MEMORY",
        "ORGANIZATION-WIDE MEMORY" in formatted,
    )
    test(
        "format contains PROJECT MEMORY",
        "PROJECT MEMORY" in formatted,
    )
    test(
        "format contains AGENT INDIVIDUAL MEMORY",
        "AGENT INDIVIDUAL MEMORY" in formatted,
    )
    test(
        "format contains agent name",
        "opencode" in formatted.lower(),
    )

    # ── Test 3: Verify memory loaded ──
    print("\n[Test Group 3] Verify memory loaded")
    for agent_id in AGENT_IDS:
        ok = verify_memory_loaded(agent_id)
        test(f"verify_memory_loaded('{agent_id}') returns bool", isinstance(ok, bool))

    # ── Test 4: Get memory status ──
    print("\n[Test Group 4] Get memory status")
    status = get_memory_status()
    test(
        "get_memory_status returns dict",
        isinstance(status, dict),
    )
    test(
        "get_memory_status has service_url",
        status.get("service_url") == "http://127.0.0.1:4105/api/v1",
    )
    test(
        "get_memory_status has checked_at",
        "checked_at" in status,
    )
    test(
        "get_memory_status has agents for all 5 agents",
        all(aid in status.get("agents", {}) for aid in AGENT_IDS),
    )

    for agent_id, agent_status in status.get("agents", {}).items():
        test(
            f"agent '{agent_id}' status has memory_files",
            "memory_files" in agent_status,
        )
        test(
            f"agent '{agent_id}' status has service_records",
            "service_records" in agent_status,
        )
        mf = agent_status.get("memory_files", {})
        for layer in ["organization", "project", "agent"]:
            test(
                f"agent '{agent_id}' memory_files has {layer}",
                layer in mf,
            )
            if layer in mf:
                test(
                    f"agent '{agent_id}' memory_files.{layer} has exists",
                    "exists" in mf[layer],
                )

    # ── Test 5: Service health ──
    print("\n[Test Group 5] Service health")
    client = MemoryServiceClient()
    health = client.health()
    if health:
        test("service health returns dict", isinstance(health, dict))
        test("service health has status", "status" in health)
    else:
        test("service health reachable", False, "service not reachable")

    stats = client.get_stats()
    if stats:
        test("service stats returns dict", isinstance(stats, dict))
    else:
        test("service stats reachable", False, "service not reachable")

    # ── Test 6: Session endpoints ──
    print("\n[Test Group 6] Session endpoints")
    session_result = client.create_session(
        context_id="test-ctx-001",
        agent_id="opencode",
        project_id="project-zero",
        title="Test session",
    )
    test("create_session returns dict", isinstance(session_result, dict))
    if session_result:
        test("create_session returns context_id", session_result.get("context_id") == "test-ctx-001")

    session = client.get_session("test-ctx-001")
    test("get_session returns dict", isinstance(session, dict))
    if session:
        test("get_session has context_id", session.get("context_id") == "test-ctx-001")

    # ── Test 7: Record CRUD ──
    print("\n[Test Group 7] Record CRUD")
    record_result = client.query_records(agent_id="opencode", status="active")
    test("query_records returns dict", isinstance(record_result, dict))
    if record_result:
        test("query_records has records key", "records" in record_result)

    search_result = client.search_records("memory", limit=10)
    test("search_records returns dict", isinstance(search_result, dict))
    if search_result:
        test("search_records has results key", "results" in search_result)

    conflicts = client.get_conflicts()
    test("get_conflicts returns dict", isinstance(conflicts, dict))

    # ── Summary ──
    print("\n" + "=" * 60)
    print(f"Results: {PASS} passed, {FAIL} failed out of {PASS + FAIL} tests")
    print("=" * 60)

    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
