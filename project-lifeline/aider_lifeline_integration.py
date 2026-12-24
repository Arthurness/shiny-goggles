#!/usr/bin/env python3
"""
aider_lifeline_integration.py — LIFELINE Stage 5 Workshop Integration for Aider.

Adds transaction safety, checkpoint-before-destructive-operations, and idempotent
retries to the Aider A2A bridge workflow.

No LLM dependency — pure deterministic Python.
"""

import json
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, Optional

LIFELINE_BASE = "http://127.0.0.1:4104"


class AiderLifelineIntegration:
    """
    Integrates Aider bridge with LIFELINE task protection. Provides:

    - Checkpoint before destructive file operations
    - Idempotent task enqueue (no duplicate edits)
    - Safe recovery — destructive tasks require manual approval
    - Task state preservation on provider failure
    """

    DESTRUCTIVE_OPERATIONS = {
        "delete", "remove", "drop", "truncate", "wipe", "clear",
        "reset", "destroy", "format", "overwrite", "replace",
        "rm ", "unlink", "purge",
    }

    def __init__(self, agent_id: str = "aider", project_id: str = "project-lifeline"):
        self.agent_id = agent_id
        self.project_id = project_id

    def _is_destructive(self, description: str, payload: dict) -> bool:
        """Check if a task involves potentially destructive operations."""
        text = (description + " " + json.dumps(payload)).lower()
        return any(kw in text for kw in self.DESTRUCTIVE_OPERATIONS)

    def enqueue_task(
        self,
        description: str,
        payload: Dict[str, Any],
        idempotency_key: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Enqueue a task with idempotency key to prevent duplicate edits."""
        data = json.dumps({
            "agent_id": self.agent_id,
            "project_id": self.project_id,
            "description": description,
            "priority": "normal",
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

    def checkpoint_before_edit(
        self,
        task_id: str,
        files_to_modify: list,
        pending_actions: list,
        description: str,
    ) -> Optional[Dict[str, Any]]:
        """Save checkpoint before making file edits."""
        checkpoint = {
            "files_to_modify": files_to_modify,
            "pending_actions": pending_actions,
            "edit_description": description,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        data = json.dumps({
            "checkpoint": checkpoint,
            "files_modified": files_to_modify,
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
        """Mark task as completed."""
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
        recovery_action: str = "await_recovery",
        preserve_checkpoint: bool = True,
    ) -> Optional[Dict[str, Any]]:
        """Mark task as failed. Destructive tasks go to awaiting_recovery."""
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

    def recover_task(
        self,
        task_id: str,
        manual_approved: bool = False,
    ) -> Optional[Dict[str, Any]]:
        """Request task recovery. Destructive tasks require manual approval."""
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

    def get_recovery_checklist(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Get recovery checklist for a task."""
        req = urllib.request.Request(
            f"{LIFELINE_BASE}/v1/tasks/{task_id}/recovery-checklist",
            method="GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return json.loads(r.read())
        except Exception as e:
            print(f"LIFELINE checklist error: {e}", flush=True)
            return None


def safe_edit_workflow(
    integration: AiderLifelineIntegration,
    description: str,
    payload: dict,
    edit_callable,
    idempotency_key: Optional[str] = None,
    manual_approved: bool = False,
) -> dict:
    """
    Execute an edit workflow with LIFELINE protection:
    1. Enqueue task (idempotent)
    2. Checkpoint before edit
    3. Execute edit callable
    4. Mark completed
    5. On failure: mark failed, preserve checkpoint

    Destructive tasks require manual_approved=True to recover.
    """
    # Step 1: Enqueue
    task = integration.enqueue_task(description, payload, idempotency_key=idempotency_key)
    if not task:
        raise RuntimeError("Failed to enqueue LIFELINE task")
    task_id = task["task_id"]

    # Check if destructive — requires manual approval for recovery
    is_destructive = integration._is_destructive(description, payload)

    try:
        # Step 2: Checkpoint before edit
        integration.checkpoint_before_edit(
            task_id,
            files_to_modify=payload.get("files_modified", []),
            pending_actions=payload.get("pending_actions", []),
            description=description,
        )

        # Step 3: Execute edit
        result = edit_callable(task_id)

        # Step 4: Mark completed
        integration.mark_completed(
            task_id,
            output=str(result),
            files_modified=payload.get("files_modified", []),
        )

        return {"task_id": task_id, "status": "completed", "result": result, "destructive": is_destructive}

    except Exception as e:
        # Step 5: Mark failed
        recovery_action = "await_recovery" if is_destructive else "queue_for_later"
        integration.mark_failed(
            task_id,
            failure_reason=str(e),
            recovery_action=recovery_action,
            preserve_checkpoint=True,
        )
        # If destructive and not manually approved, task stays in awaiting_recovery
        if is_destructive and not manual_approved:
            integration.recover_task(task_id, manual_approved=False)
        raise