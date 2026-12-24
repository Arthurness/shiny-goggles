#!/usr/bin/env python3
"""
recovery_detector.py — Provider recovery detection for LIFELINE.

Probes provider endpoints after cooldown expires to detect when a provider
has recovered from rate-limiting or outage. Transitions providers from
rate_limited/quota_exhausted back to healthy.

No LLM dependency — pure deterministic Python.
"""

import time
import urllib.request
import urllib.error
from datetime import datetime, timezone
from typing import Optional, Dict, Any, Callable
from dataclasses import dataclass, field


@dataclass
class RecoveryProbe:
    """A single recovery probe result."""
    provider_id: str
    timestamp: str
    success: bool
    http_status: Optional[int]
    latency_ms: Optional[float]
    error: Optional[str]


class RecoveryDetector:
    """
    Detects provider recovery by probing endpoints after cooldown expires.

    Responsibilities:
    - Track which providers are in cooldown and when they can be retried
    - Probe provider endpoints to test recovery
    - Transition provider from rate_limited/quota_exhausted -> healthy on success
    - Re-enable queue processing for recovered providers
    """

    def __init__(self, probe_timeout: int = 10):
        self.probe_timeout = probe_timeout
        self._probe_history: dict[str, list[RecoveryProbe]] = {}
        self._recovery_callbacks: list[Callable[[str], None]] = []

    def register_recovery_callback(self, callback: Callable[[str], None]):
        """Register a callback to call when a provider recovers."""
        self._recovery_callbacks.append(callback)

    def should_probe(
        self,
        provider_id: str,
        cooldown_until: Optional[str],
        health: str,
    ) -> bool:
        """
        Determine if a provider should be probed for recovery.

        Args:
            provider_id: Provider identifier
            cooldown_until: ISO 8601 timestamp when cooldown expires
            health: Current provider health status

        Returns:
            True if the provider should be probed now
        """
        # Only probe rate-limited or quota-exhausted providers
        if health not in ("rate_limited", "quota_exhausted", "unavailable"):
            return False

        # If cooldown_until is set, wait until it expires
        if cooldown_until:
            try:
                cooldown_dt = datetime.fromisoformat(cooldown_until.replace("Z", "+00:00"))
                if datetime.now(timezone.utc) < cooldown_dt:
                    return False
            except Exception:
                # If we can't parse, don't probe yet
                return False

        return True

    def probe(
        self,
        provider_id: str,
        endpoint: str,
        method: str = "HEAD",
    ) -> RecoveryProbe:
        """
        Probe a provider endpoint to test recovery.

        Args:
            provider_id: Provider identifier
            endpoint: Provider API endpoint URL
            method: HTTP method to use (HEAD is lightweight)

        Returns:
            RecoveryProbe with success/failure info
        """
        start = time.time()
        timestamp = datetime.now(timezone.utc).isoformat()

        try:
            req = urllib.request.Request(endpoint, method=method)
            req.add_header("User-Agent", "LIFELINE-RecoveryDetector/1.0")
            with urllib.request.urlopen(req, timeout=self.probe_timeout) as response:
                latency_ms = round((time.time() - start) * 1000, 2)
                success = response.status < 500
                probe = RecoveryProbe(
                    provider_id=provider_id,
                    timestamp=timestamp,
                    success=success,
                    http_status=response.status,
                    latency_ms=latency_ms,
                    error=None,
                )
        except urllib.error.HTTPError as e:
            latency_ms = round((time.time() - start) * 1000, 2)
            # urllib raises HTTPError for 4xx/5xx, but status < 500 means the
            # provider is reachable (e.g. 404 on root path is not an outage).
            success = e.code < 500
            probe = RecoveryProbe(
                provider_id=provider_id,
                timestamp=timestamp,
                success=success,
                http_status=e.code,
                latency_ms=latency_ms,
                error=None if success else f"HTTP {e.code}",
            )
        except Exception as e:
            probe = RecoveryProbe(
                provider_id=provider_id,
                timestamp=timestamp,
                success=False,
                http_status=None,
                latency_ms=None,
                error=str(e),
            )

        # Record in history
        if provider_id not in self._probe_history:
            self._probe_history[provider_id] = []
        self._probe_history[provider_id].append(probe)
        if len(self._probe_history[provider_id]) > 50:
            self._probe_history[provider_id] = self._probe_history[provider_id][-50:]

        return probe

    def probe_if_ready(
        self,
        provider_id: str,
        endpoint: str,
        cooldown_until: Optional[str],
        health: str,
    ) -> Optional[RecoveryProbe]:
        """
        Probe a provider if it's ready for recovery testing.

        Returns the probe result, or None if not ready.
        """
        if not self.should_probe(provider_id, cooldown_until, health):
            return None
        return self.probe(provider_id, endpoint)

    def get_recovery_history(self, provider_id: str) -> list[RecoveryProbe]:
        """Get probe history for a provider."""
        return self._probe_history.get(provider_id, [])

    def get_last_probe(self, provider_id: str) -> Optional[RecoveryProbe]:
        """Get the most recent probe for a provider."""
        history = self._probe_history.get(provider_id, [])
        return history[-1] if history else None

    def notify_recovery(self, provider_id: str):
        """Notify registered callbacks that a provider has recovered."""
        for callback in self._recovery_callbacks:
            try:
                callback(provider_id)
            except Exception:
                pass  # Don't let callback failures break recovery detection