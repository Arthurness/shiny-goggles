#!/usr/bin/env python3
"""
retry_scheduler.py — Retry scheduling with bounded exponential backoff + jitter.

Schedules retries for failed requests, respecting provider-provided Retry-After
headers. Never retries continuously. Never retries exhausted quotas indefinitely.

No LLM dependency — pure deterministic Python.
"""

import random
import time
from datetime import datetime, timezone
from typing import Optional, Dict, Any
from dataclasses import dataclass, field


@dataclass
class RetrySchedule:
    """A scheduled retry attempt."""
    attempt_number: int
    scheduled_at: str          # ISO 8601 timestamp when retry should occur
    delay_seconds: int         # Delay from now until scheduled_at
    reason: str                # Why this retry is scheduled
    provider_id: str
    model: Optional[str] = None
    agent_id: str = "unknown"


class RetryScheduler:
    """
    Schedules retries with bounded exponential backoff and jitter.

    Rules:
    - Respect provider-provided Retry-After header
    - Bounded max retries (default 3)
    - Exponential backoff: base * 2^(attempt-1)
    - Jitter: random fraction to prevent thundering herd
    - Never retry exhausted quotas indefinitely
    - Never retry continuously
    """

    def __init__(
        self,
        max_retries: int = 3,
        base_delay: int = 1,        # Base delay in seconds
        max_delay: int = 3600,      # Max delay in seconds (1 hour)
        jitter_factor: float = 0.1, # Jitter as fraction of delay (0-1)
    ):
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.jitter_factor = jitter_factor
        self._schedules: dict[str, list[RetrySchedule]] = {}  # task_id -> schedules

    def schedule_retry(
        self,
        task_id: str,
        provider_id: str,
        retry_after: Optional[int] = None,
        is_quota_exhausted: bool = False,
        current_attempt: int = 0,
        model: Optional[str] = None,
        agent_id: str = "unknown",
    ) -> Optional[RetrySchedule]:
        """
        Schedule the next retry for a failed task.

        Returns None if no more retries should be attempted.

        Args:
            task_id: Unique task identifier
            provider_id: Provider that failed
            retry_after: Provider-specified Retry-After in seconds
            is_quota_exhausted: Whether the failure is quota-related
            current_attempt: Current retry attempt number (0-based)
            model: Model being requested
            agent_id: ID of the requesting agent

        Returns:
            RetrySchedule if a retry should be attempted, None otherwise
        """
        # Never retry exhausted quotas indefinitely
        if is_quota_exhausted:
            if current_attempt >= 1:
                # Only one retry for quota exhaustion
                return None

        # Check max retries
        if current_attempt >= self.max_retries:
            return None

        attempt_number = current_attempt + 1

        # Calculate delay
        if retry_after is not None and retry_after > 0:
            # Respect provider-specified retry time
            delay = min(retry_after, self.max_delay)
            reason = f"provider_retry_after_{retry_after}s"
        else:
            # Bounded exponential backoff with jitter
            exponential_delay = self.base_delay * (2 ** (attempt_number - 1))
            delay = min(exponential_delay, self.max_delay)

            # Add jitter
            jitter = int(delay * self.jitter_factor * random.random())
            delay = delay + jitter
            reason = f"exponential_backoff_attempt_{attempt_number}"

        # Ensure minimum delay of 1 second
        delay = max(1, delay)

        scheduled_at = datetime.fromtimestamp(
            time.time() + delay, tz=timezone.utc
        ).isoformat()

        schedule = RetrySchedule(
            attempt_number=attempt_number,
            scheduled_at=scheduled_at,
            delay_seconds=delay,
            reason=reason,
            provider_id=provider_id,
            model=model,
            agent_id=agent_id,
        )

        if task_id not in self._schedules:
            self._schedules[task_id] = []
        self._schedules[task_id].append(schedule)

        return schedule

    def get_pending_retries(self, task_id: str) -> list[RetrySchedule]:
        """Get all scheduled retries for a task."""
        return self._schedules.get(task_id, [])

    def get_due_retries(self) -> list[RetrySchedule]:
        """Get all retries whose scheduled time has passed."""
        now = datetime.now(timezone.utc)
        due = []
        for task_id, schedules in self._schedules.items():
            for schedule in schedules:
                scheduled_dt = datetime.fromisoformat(schedule.scheduled_at.replace("Z", "+00:00"))
                if scheduled_dt <= now:
                    due.append(schedule)
        return due

    def clear_task(self, task_id: str):
        """Remove all schedules for a task."""
        self._schedules.pop(task_id, None)

    def can_retry(
        self,
        task_id: str,
        is_quota_exhausted: bool = False,
        current_attempt: int = 0,
    ) -> bool:
        """Check if a task can be retried."""
        if is_quota_exhausted and current_attempt >= 1:
            return False
        return current_attempt < self.max_retries