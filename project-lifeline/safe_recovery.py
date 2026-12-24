#!/usr/bin/env python3
"""
safe_recovery.py — Safe task recovery for LIFELINE Stage 3.

Implements:
- Task classification (safe vs destructive vs uncertain)
- Recovery check validation before resuming potentially unsafe work
- Duplicate execution prevention via idempotency keys
- Stale task detection (tasks in "running" too long without checkpoint)
- Task lifecycle state transition validation

No LLM dependency — pure deterministic Python.
"""

import time
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from enum import Enum


class TaskClassification(Enum):
    """Task safety classification for recovery decisions."""
    SAFE = "safe"              # Read-only, idempotent, safe to retry
    DESTRUCTIVE = "destructive"  # Writes/deletes data, requires manual approval
    UNCERTAIN = "uncertain"    # Cannot determine safety, requires review


class TaskState(Enum):
    """Valid task lifecycle states."""
    QUEUED = "queued"
    RUNNING = "running"
    CHECKPOINTED = "checkpointed"
    COMPLETED = "completed"
    FAILED = "failed"
    AWAITING_RECOVERY = "awaiting_recovery"

    # Valid transitions
    _VALID_TRANSITIONS = {
        QUEUED: {RUNNING, FAILED, AWAITING_RECOVERY},
        RUNNING: {CHECKPOINTED, COMPLETED, FAILED, AWAITING_RECOVERY},
        CHECKPOINTED: {RUNNING, COMPLETED, FAILED, AWAITING_RECOVERY},
        COMPLETED: set(),  # Terminal
        FAILED: {QUEUED, AWAITING_RECOVERY},  # Can be re-queued or sent to recovery
        AWAITING_RECOVERY: {QUEUED, RUNNING, FAILED},
    }

    @classmethod
    def can_transition(cls, from_state: str, to_state: str) -> bool:
        """Check if a state transition is valid."""
        try:
            from_enum = cls(from_state)
            to_enum = cls(to_state)
            return to_enum in cls._VALID_TRANSITIONS.get(from_enum, set())
        except ValueError:
            return False


@dataclass
class TaskClassificationResult:
    """Result of classifying a task's safety."""
    task_id: str
    classification: TaskClassification
    reason: str
    requires_manual_approval: bool
    destructive_indicators: List[str] = field(default_factory=list)


@dataclass
class StaleTaskInfo:
    """Info about a stale/interrupted task."""
    task_id: str
    agent_id: str
    status: str
    last_checkpoint_at: Optional[str]
    started_at: Optional[str]
    stale_seconds: int
    recovery_required: bool


class SafeRecoveryManager:
    """
    Manages safe task recovery with classification and duplicate prevention.

    Responsibilities:
    - Classify tasks as safe/destructive/uncertain based on description and payload
    - Validate state transitions
    - Detect stale/interrupted tasks
    - Require manual approval for destructive task recovery
    - Prevent duplicate execution via idempotency key tracking
    """

    # Keywords that indicate potentially destructive operations
    DESTRUCTIVE_KEYWORDS = [
        "delete", "remove", "drop", "truncate", "wipe", "clear",
        "reset", "destroy", "format", "overwrite", "replace",
        "rm ", "unlink", "purge", "eradicate",
    ]

    # Keywords that indicate read-only/safe operations
    SAFE_KEYWORDS = [
        "read", "list", "show", "view", "inspect", "analyze",
        "report", "summarize", "check", "verify", "test",
        "lint", "format", "lint", "health", "status",
    ]

    # Default stale threshold: task running for >10 minutes without checkpoint
    STALE_THRESHOLD_SECONDS = 600

    def __init__(self, db):
        self.db = db
        # Track idempotency keys to prevent duplicate execution
        self._idempotency_keys: dict[str, str] = {}  # key -> task_id
        self._lock = __import__("threading").Lock()

    def classify_task(
        self,
        task_id: str,
        description: str,
        payload: Dict[str, Any],
        agent_id: str,
    ) -> TaskClassificationResult:
        """
        Classify a task's safety for recovery purposes.

        Args:
            task_id: Task identifier
            description: Human-readable task description
            payload: Task payload dict
            agent_id: ID of the agent assigned to the task

        Returns:
            TaskClassificationResult with classification and approval requirement
        """
        text = (description + " " + str(payload)).lower()
        destructive_found = []
        safe_found = []

        for kw in self.DESTRUCTIVE_KEYWORDS:
            if kw in text:
                destructive_found.append(kw)

        for kw in self.SAFE_KEYWORDS:
            if kw in text:
                safe_found.append(kw)

        # Check payload for destructive operations
        files_modified = payload.get("files_modified", [])
        pending_actions = payload.get("pending_actions", [])
        if files_modified or pending_actions:
            # Check if any pending actions sound destructive
            for action in pending_actions:
                action_lower = str(action).lower()
                for kw in self.DESTRUCTIVE_KEYWORDS:
                    if kw in action_lower:
                        destructive_found.append(f"pending_action:{kw}")

        # Determine classification
        if destructive_found and not safe_found:
            classification = TaskClassification.DESTRUCTIVE
            requires_approval = True
            reason = f"Task contains destructive keywords: {', '.join(destructive_found[:5])}"
        elif destructive_found and safe_found:
            classification = TaskClassification.UNCERTAIN
            requires_approval = True
            reason = ("Task contains both safe and destructive indicators; "
                      f"destructive: {', '.join(destructive_found[:3])}")
        elif safe_found and not destructive_found:
            classification = TaskClassification.SAFE
            requires_approval = False
            reason = f"Task appears safe (keywords: {', '.join(safe_found[:3])})"
        else:
            classification = TaskClassification.UNCERTAIN
            requires_approval = True
            reason = "No clear safety indicators; defaulting to uncertain"

        return TaskClassificationResult(
            task_id=task_id,
            classification=classification,
            reason=reason,
            requires_manual_approval=requires_approval,
            destructive_indicators=destructive_found,
        )

    def validate_transition(
        self,
        from_state: str,
        to_state: str,
    ) -> bool:
        """Validate that a task state transition is allowed."""
        return TaskState.can_transition(from_state, to_state)

    def detect_stale_tasks(
        self,
        tasks: List[Dict[str, Any]],
        threshold_seconds: Optional[int] = None,
    ) -> List[StaleTaskInfo]:
        """
        Detect tasks that appear stale/interrupted.

        A task is stale if:
        - Status is 'running' or 'checkpointed'
        - No checkpoint update within threshold_seconds
        - Or started_at is old with no recent activity

        Args:
            tasks: List of task dicts
            threshold_seconds: Override default stale threshold

        Returns:
            List of StaleTaskInfo for stale tasks
        """
        threshold = threshold_seconds or self.STALE_THRESHOLD_SECONDS
        now = time.time()
        stale = []

        for task in tasks:
            status = task.get("status", "")
            if status not in ("running", "checkpointed"):
                continue

            # Determine last activity time
            last_activity = None
            if task.get("last_checkpoint_at"):
                try:
                    last_activity = datetime.fromisoformat(
                        task["last_checkpoint_at"].replace("Z", "+00:00")
                    ).timestamp()
                except Exception:
                    pass
            elif task.get("started_at"):
                try:
                    last_activity = datetime.fromisoformat(
                        task["started_at"].replace("Z", "+00:00")
                    ).timestamp()
                except Exception:
                    pass

            if last_activity is None:
                # No activity timestamp — potentially stale
                stale_seconds = threshold  # Treat as stale
            else:
                stale_seconds = int(now - last_activity)

            if stale_seconds > threshold:
                stale.append(StaleTaskInfo(
                    task_id=task["task_id"],
                    agent_id=task.get("agent_id", "unknown"),
                    status=status,
                    last_checkpoint_at=task.get("last_checkpoint_at"),
                    started_at=task.get("started_at"),
                    stale_seconds=stale_seconds,
                    recovery_required=True,
                ))

        return stale

    def check_idempotency(
        self,
        idempotency_key: Optional[str],
        task_id: str,
    ) -> Optional[str]:
        """
        Check if an idempotency key has already been used.

        Returns the existing task_id if the key was already used, None otherwise.
        """
        if not idempotency_key:
            return None
        with self._lock:
            existing = self._idempotency_keys.get(idempotency_key)
            if existing and existing != task_id:
                return existing
            self._idempotency_keys[idempotency_key] = task_id
            return None

    def record_idempotency_key(
        self,
        idempotency_key: str,
        task_id: str,
    ):
        """Record an idempotency key for duplicate prevention."""
        with self._lock:
            self._idempotency_keys[idempotency_key] = task_id

    def requires_manual_recovery(
        self,
        classification: TaskClassificationResult,
    ) -> bool:
        """Determine if a task requires manual approval before recovery."""
        return classification.requires_manual_approval

    def get_recovery_checklist(
        self,
        task_id: str,
        classification: TaskClassificationResult,
        stale_info: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Build a recovery checklist for a task.

        Returns what needs to be verified before resuming the task.
        """
        checklist = {
            "task_id": task_id,
            "classification": classification.classification.value,
            "requires_manual_approval": classification.requires_manual_approval,
            "classification_reason": classification.reason,
            "checks": [],
        }

        # Always required checks
        checklist["checks"].append({
            "id": "task_exists",
            "description": "Task record exists and is readable",
            "required": True,
        })

        checklist["checks"].append({
            "id": "state_transition_valid",
            "description": "Proposed state transition is valid per lifecycle rules",
            "required": True,
        })

        if stale_info:
            checklist["checks"].append({
                "id": "stale_task_detected",
                "description": f"Task was interrupted ({stale_info.get('stale_seconds', 0)}s without checkpoint)",
                "required": True,
                "details": {
                    "last_checkpoint_at": stale_info.get("last_checkpoint_at"),
                    "started_at": stale_info.get("started_at"),
                    "stale_seconds": stale_info.get("stale_seconds", 0),
                },
            })

        if classification.classification == TaskClassification.DESTRUCTIVE:
            checklist["checks"].append({
                "id": "manual_approval_destructive",
                "description": "Manual approval required for destructive task recovery",
                "required": True,
                "details": {
                    "destructive_indicators": classification.destructive_indicators,
                },
            })

        if classification.classification == TaskClassification.UNCERTAIN:
            checklist["checks"].append({
                "id": "manual_review_uncertain",
                "description": "Manual review required — safety cannot be determined",
                "required": True,
            })

        if classification.classification == TaskClassification.SAFE:
            checklist["checks"].append({
                "id": "auto_recovery_allowed",
                "description": "Task classified as safe — auto-recovery permitted",
                "required": False,
            })

        # Check for duplicate execution prevention
        checklist["checks"].append({
            "id": "duplicate_prevention",
            "description": "Verify task is not already being executed elsewhere",
            "required": True,
        })

        return checklist