#!/usr/bin/env python3
"""
opencode_lifeline_integration.py — LIFELINE Stage 5 Workshop Integration for OpenCode.

Wires LIFELINE rate-limit detection, task checkpoints, and state preservation
into the OpenCode A2A bridge workflow. Runs as a helper module imported by
opencode-a2a-bridge.py or used standalone.

No LLM dependency — pure deterministic Python.
"""

import json
import urllib.request
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

LIFELINE_BASE = "http://127.0.0.1:4104"


class OpenCodeLifelineIntegration:
    """
    Integrates OpenCode bridge with LIFELINE task protection and rate-limit
    resilience. Provides:

    - Checkpoint before significant work
    - Task state preservation on provider 429/503
    - Rate-limit aware task routing
    - Task recovery on restart
    """

    def __init__(self, agent_id: str = "opencode", project_id: str = "project-lifeline"):
        self.agent_id = agent_id
        self.project_id = project_id

    def enqueue_task(
        self,
        description: str,
        payload: Dict[str, Any],
        priority: str = "normal",
        idempotency_key: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Enqueue a task in LIFELINE before starting work."""
        data = json.dumps({
            "agent_id": self.agent_id,
            "project_id": self.project_id,
            "description": description,
            "priority": priority,
            "payload": payload,
            "idempotency_key": idempotency_key,
        }).encode()
        req = urllib.request.Request(
            f"{LIFELINE_BASE}/v1/tasks",
            data=data,
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return json.loads(r.read()).get("data")
        except Exception as e:
            print(f"LIFELINE enqueue error: {e}", flush=True)
            return None

    def checkpoint(
        self,
        task_id: str,
        checkpoint: Dict[str, Any],
        files_modified: list,
        pending_actions: list,
    ) -> Optional[Dict[str, Any]]:
        """Save task checkpoint before significant work."""
        data = json.dumps({
            "checkpoint": checkpoint,
            "files_modified": files_modified,
            "pending_actions": pending_actions,
        }).encode()
        req = urllib.request.Request(
            f"{LIFELINE_BASE}/v1/tasks/{task_id}/checkpoint",
            data=data,
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return json.loads(r.read()).get("data")
        except Exception as e:
            print(f"LIFELINE checkpoint error: {e}", flush=True)
            return None

    def mark_completed(
        self,
        task_id: str,
        output: str,
        files_modified: list,
    ) -> Optional[Dict[str, Any]]:
        """Mark task as completed with output."""
        data = json.dumps({
            "output": output,
            "files_modified": files_modified,
            "result": "success",
        }).encode()
        req = urllib.request.Request(
            f"{LIFELINE_BASE}/v1/tasks/{task_id}/complete",
            data=data,
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return json.loads(r.read()).get("data")
        except Exception as e:
            print(f"LIFELINE complete error: {e}", flush=True)
            return None

    def mark_failed(
        self,
        task_id: str,
        failure_reason: str,
        recovery_action: str = "queue_for_later",
        preserve_checkpoint: bool = True,
    ) -> Optional[Dict[str, Any]]:
        """Mark task as failed with recovery info."""
        data = json.dumps({
            "failure_reason": failure_reason,
            "recovery_action": recovery_action,
            "preserve_checkpoint": preserve_checkpoint,
        }).encode()
        req = urllib.request.Request(
            f"{LIFELINE_BASE}/v1/tasks/{task_id}/fail",
            data=data,
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return json.loads(r.read()).get("data")
        except Exception as e:
            print(f"LIFELINE fail error: {e}", flush=True)
            return None

    def get_stale_tasks(self) -> list:
        """Get stale/interrupted tasks for this agent."""
        req = urllib.request.Request(
            f"{LIFELINE_BASE}/v1/tasks/stale",
            method="GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                result = json.loads(r.read())
                return [
                    t for t in result.get("stale_tasks", [])
                    if t.get("agent_id") == self.agent_id
                ]
        except Exception as e:
            print(f"LIFELINE stale tasks error: {e}", flush=True)
            return []

    def recover_task(
        self,
        task_id: str,
        manual_approved: bool = False,
    ) -> Optional[Dict[str, Any]]:
        """Request task recovery with optional manual approval."""
        data = json.dumps({
            "recovery_mode": "resume_from_checkpoint",
            "manual_approved": manual_approved,
        }).encode()
        req = urllib.request.Request(
            f"{LIFELINE_BASE}/v1/tasks/{task_id}/recover",
            data=data,
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return json.loads(r.read()).get("data")
        except Exception as e:
            print(f"LIFELINE recover error: {e}", flush=True)
            return None


# Convenience: create a task + checkpoint helper for OpenCode workflows
def run_with_lifeline_protection(
    integration: OpenCodeLifelineIntegration,
    description: str,
    payload: Dict[str, Any],
    work_callable,
    idempotency_key: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Execute work with full LIFELINE protection:
    1. Enqueue task
    2. Execute work callable
    3. Checkpoint after completion
    4. Mark task completed
    5. On failure: mark failed, preserve checkpoint

    Returns the result dict from work_callable, or raises on unrecoverable error.
    """
    # Step 1: Enqueue
    task = integration.enqueue_task(description, payload, idempotency_key=idempotency_key)
    if not task:
        raise RuntimeError("Failed to enqueue LIFELINE task")
    task_id = task["task_id"]

    try:
        # Step 2: Execute work
        result = work_callable(task_id)

        # Step 3: Checkpoint
        integration.checkpoint(
            task_id,
            checkpoint={"result_summary": str(result)[:500]},
            files_modified=payload.get("files_modified", []),
            pending_actions=payload.get("pending_actions", []),
        )

        # Step 4: Mark completed
        integration.mark_completed(
            task_id,
            output=str(result),
            files_modified=payload.get("files_modified", []),
        )

        return {"task_id": task_id, "status": "completed", "result": result}

    except Exception as e:
        # Step 5: Mark failed, preserve checkpoint
        integration.mark_failed(
            task_id,
            failure_reason=str(e),
            recovery_action="queue_for_later",
            preserve_checkpoint=True,
        )
        raise