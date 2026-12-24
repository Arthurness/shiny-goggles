#!/usr/bin/env python3
"""
circuit_breaker.py — Per-provider circuit breaker for LIFELINE.

Implements the circuit breaker pattern to prevent hammering a rate-limited
provider. States: closed (normal), open (reject requests), half-open (test
recovery after cooldown).

No LLM dependency — pure deterministic Python.
"""

import time
from datetime import datetime, timezone
from typing import Optional, Dict, Any
from enum import Enum
from dataclasses import dataclass, field


class CircuitState(Enum):
    CLOSED = "closed"      # Normal operation, requests pass through
    OPEN = "open"          # Circuit tripped, requests rejected
    HALF_OPEN = "half_open"  # Testing if provider has recovered


@dataclass
class CircuitBreakerConfig:
    """Configuration for a circuit breaker."""
    failure_threshold: int = 5          # Consecutive failures to trip
    recovery_timeout: int = 60          # Seconds before trying half-open
    half_open_max_requests: int = 3     # Max requests in half-open state
    success_threshold: int = 2          # Successes needed to close from half-open


@dataclass
class CircuitBreakerRecord:
    """A single circuit breaker event."""
    timestamp: str
    provider_id: str
    from_state: str
    to_state: str
    reason: str
    consecutive_failures: int


class CircuitBreaker:
    """
    Circuit breaker for a single provider.

    States:
    - CLOSED: Requests allowed. Consecutive failures count up.
    - OPEN: Requests rejected immediately. After recovery_timeout, moves to HALF_OPEN.
    - HALF_OPEN: Limited requests allowed to test recovery.
      - Success -> move toward CLOSED (after success_threshold successes)
      - Failure -> move back to OPEN
    """

    def __init__(
        self,
        provider_id: str,
        config: Optional[CircuitBreakerConfig] = None,
    ):
        self.provider_id = provider_id
        self.config = config or CircuitBreakerConfig()
        self.state = CircuitState.CLOSED
        self.consecutive_failures = 0
        self.consecutive_successes = 0
        self.tripped_at: Optional[float] = None
        self.half_open_requests = 0
        self.history: list[CircuitBreakerRecord] = []

    def record_success(self):
        """Record a successful request."""
        if self.state == CircuitState.HALF_OPEN:
            self.consecutive_successes += 1
            if self.consecutive_successes >= self.config.success_threshold:
                self._transition(CircuitState.CLOSED, "recovery_confirmed")
        else:
            self.consecutive_failures = 0
            self.consecutive_successes = 0

    def record_failure(self, http_status: Optional[int] = None):
        """Record a failed request."""
        self.consecutive_failures += 1
        self.consecutive_successes = 0

        if self.state == CircuitState.HALF_OPEN:
            # Any failure in half-open trips back to open
            self._transition(CircuitState.OPEN, "half_open_failure")
            self.tripped_at = time.time()
        elif self.state == CircuitState.CLOSED:
            if self.consecutive_failures >= self.config.failure_threshold:
                self._transition(CircuitState.OPEN, "threshold_reached")
                self.tripped_at = time.time()

    def allow_request(self) -> bool:
        """
        Check if a request is allowed through the circuit breaker.

        Returns True if the request should be allowed, False if rejected.
        """
        if self.state == CircuitState.CLOSED:
            return True

        if self.state == CircuitState.OPEN:
            # Check if recovery timeout has elapsed
            if self.tripped_at is not None:
                elapsed = time.time() - self.tripped_at
                if elapsed >= self.config.recovery_timeout:
                    self._transition(CircuitState.HALF_OPEN, "recovery_timeout_elapsed")
                    self.half_open_requests = 0
                    return True
            return False

        if self.state == CircuitState.HALF_OPEN:
            # Allow limited requests to test recovery
            if self.half_open_requests < self.config.half_open_max_requests:
                self.half_open_requests += 1
                return True
            return False

        return False

    def get_status(self) -> Dict[str, Any]:
        """Get current circuit breaker status."""
        retry_after = 0
        if self.state == CircuitState.OPEN and self.tripped_at is not None:
            elapsed = time.time() - self.tripped_at
            retry_after = max(0, int(self.config.recovery_timeout - elapsed))

        return {
            "provider_id": self.provider_id,
            "state": self.state.value,
            "consecutive_failures": self.consecutive_failures,
            "consecutive_successes": self.consecutive_successes,
            "retry_after_seconds": retry_after,
            "tripped_at": (
                datetime.fromtimestamp(self.tripped_at, tz=timezone.utc).isoformat()
                if self.tripped_at else None
            ),
            "config": {
                "failure_threshold": self.config.failure_threshold,
                "recovery_timeout": self.config.recovery_timeout,
                "half_open_max_requests": self.config.half_open_max_requests,
                "success_threshold": self.config.success_threshold,
            },
        }

    def _transition(self, new_state: CircuitState, reason: str):
        """Transition to a new state and record the event."""
        record = CircuitBreakerRecord(
            timestamp=datetime.now(timezone.utc).isoformat(),
            provider_id=self.provider_id,
            from_state=self.state.value,
            to_state=new_state.value,
            reason=reason,
            consecutive_failures=self.consecutive_failures,
        )
        self.history.append(record)
        # Keep only last 100 events
        if len(self.history) > 100:
            self.history = self.history[-100:]
        self.state = new_state

    def reset(self):
        """Reset the circuit breaker to closed state."""
        self._transition(CircuitState.CLOSED, "manual_reset")
        self.consecutive_failures = 0
        self.consecutive_successes = 0
        self.tripped_at = None
        self.half_open_requests = 0