#!/usr/bin/env python3
"""
cost_control.py — Explicit cost controls for LIFELINE Stage 4.

Tracks usage per provider/model and blocks paid inference without
Arthur's explicit authorisation. Prevents credential bypass and quota evasion.
"""

import threading
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field


@dataclass
class CostControlPolicy:
    """Policy for cost control."""
    require_authorisation_for_paid: bool = True
    max_daily_cost_usd: Optional[float] = None
    max_daily_requests: Optional[int] = None
    blocked_providers: List[str] = field(default_factory=list)
    blocked_models: List[str] = field(default_factory=list)
    authorised_paid_providers: List[str] = field(default_factory=list)
    authorised_paid_models: List[str] = field(default_factory=list)


@dataclass
class UsageRecord:
    """A single usage record."""
    provider_id: str
    model: str
    timestamp: str
    estimated_cost_usd: float = 0.0
    is_paid: bool = False


class CostController:
    """
    Enforces cost controls on inference usage.

    Responsibilities:
    - Track usage per provider/model
    - Block paid inference without authorisation
    - Prevent credential bypass or quota evasion
    - Log all fallback decisions with cost impact
    """

    def __init__(self, policy: Optional[CostControlPolicy] = None):
        self._lock = threading.Lock()
        self.policy = policy or CostControlPolicy()
        self._usage: list[UsageRecord] = []
        self._daily_usage: dict[str, float] = {}  # "YYYY-MM-DD" -> cost_usd
        self._daily_requests: dict[str, int] = {}  # "YYYY-MM-DD" -> count

    def is_provider_blocked(self, provider_id: str) -> bool:
        """Check if a provider is blocked by policy."""
        return provider_id in self.policy.blocked_providers

    def is_model_blocked(self, model: str) -> bool:
        """Check if a model is blocked by policy."""
        return model in self.policy.blocked_models

    def is_paid_authorised(self, provider_id: str, model: str) -> bool:
        """Check if paid inference is authorised for this provider/model."""
        if not self.policy.require_authorisation_for_paid:
            return True
        return (
            provider_id in self.policy.authorised_paid_providers or
            model in self.policy.authorised_paid_models
        )

    def check_usage_limits(self) -> tuple[bool, Optional[str]]:
        """
        Check if daily usage limits have been exceeded.

        Returns:
            (ok, reason) — ok is True if within limits, reason explains why not
        """
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        daily_cost = self._daily_usage.get(today, 0.0)
        daily_requests = self._daily_requests.get(today, 0)

        if self.policy.max_daily_cost_usd is not None and daily_cost >= self.policy.max_daily_cost_usd:
            return False, f"Daily cost limit ${self.policy.max_daily_cost_usd} reached"

        if self.policy.max_daily_requests is not None and daily_requests >= self.policy.max_daily_requests:
            return False, f"Daily request limit {self.policy.max_daily_requests} reached"

        return True, None

    def authorise_paid_provider(self, provider_id: str, authorised_by: str = "Arthur"):
        """Authorise a provider for paid inference."""
        with self._lock:
            if provider_id not in self.policy.authorised_paid_providers:
                self.policy.authorised_paid_providers.append(provider_id)

    def authorise_paid_model(self, model: str, authorised_by: str = "Arthur"):
        """Authorise a model for paid inference."""
        with self._lock:
            if model not in self.policy.authorised_paid_models:
                self.policy.authorised_paid_models.append(model)

    def block_provider(self, provider_id: str):
        """Block a provider from being used."""
        with self._lock:
            if provider_id not in self.policy.blocked_providers:
                self.policy.blocked_providers.append(provider_id)

    def block_model(self, model: str):
        """Block a model from being used."""
        with self._lock:
            if model not in self.policy.blocked_models:
                self.policy.blocked_models.append(model)

    def can_use_provider(
        self,
        provider_id: str,
        model: str,
        is_paid: bool = False,
    ) -> tuple[bool, Optional[str]]:
        """
        Check if a provider/model can be used under current policy.

        Returns:
            (allowed, reason) — allowed is True if usage is permitted
        """
        # Check blocked lists
        if self.is_provider_blocked(provider_id):
            return False, f"Provider {provider_id} is blocked by cost control policy"

        if self.is_model_blocked(model):
            return False, f"Model {model} is blocked by cost control policy"

        # Check paid inference authorisation
        if is_paid and not self.is_paid_authorised(provider_id, model):
            return False, (
                f"Paid inference not authorised for {provider_id}/{model}. "
                f"Requires explicit authorisation from Arthur."
            )

        # Check daily limits
        ok, reason = self.check_usage_limits()
        if not ok:
            return False, reason

        return True, None

    def record_usage(
        self,
        provider_id: str,
        model: str,
        estimated_cost_usd: float = 0.0,
        is_paid: bool = False,
    ):
        """Record usage of a provider/model."""
        now = datetime.now(timezone.utc).isoformat()
        today = now[:10]  # YYYY-MM-DD

        with self._lock:
            record = UsageRecord(
                provider_id=provider_id,
                model=model,
                timestamp=now,
                estimated_cost_usd=estimated_cost_usd,
                is_paid=is_paid,
            )
            self._usage.append(record)

            # Keep only last 1000 records
            if len(self._usage) > 1000:
                self._usage = self._usage[-1000:]

            # Update daily totals
            self._daily_usage[today] = self._daily_usage.get(today, 0.0) + estimated_cost_usd
            self._daily_requests[today] = self._daily_requests.get(today, 0) + 1

    def get_usage_summary(self) -> Dict[str, Any]:
        """Get usage summary for cost control dashboard."""
        with self._lock:
            today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            return {
                "total_requests": len(self._usage),
                "today_cost_usd": round(self._daily_usage.get(today, 0.0), 4),
                "today_requests": self._daily_requests.get(today, 0),
                "max_daily_cost_usd": self.policy.max_daily_cost_usd,
                "max_daily_requests": self.policy.max_daily_requests,
                "require_authorisation_for_paid": self.policy.require_authorisation_for_paid,
                "authorised_paid_providers": list(self.policy.authorised_paid_providers),
                "authorised_paid_models": list(self.policy.authorised_paid_models),
                "blocked_providers": list(self.policy.blocked_providers),
                "blocked_models": list(self.policy.blocked_models),
                "recent_usage": [
                    {
                        "provider_id": r.provider_id,
                        "model": r.model,
                        "timestamp": r.timestamp,
                        "estimated_cost_usd": r.estimated_cost_usd,
                        "is_paid": r.is_paid,
                    }
                    for r in self._usage[-10:]
                ],
            }

    def get_policy(self) -> Dict[str, Any]:
        """Get current cost control policy."""
        return {
            "require_authorisation_for_paid": self.policy.require_authorisation_for_paid,
            "max_daily_cost_usd": self.policy.max_daily_cost_usd,
            "max_daily_requests": self.policy.max_daily_requests,
            "blocked_providers": list(self.policy.blocked_providers),
            "blocked_models": list(self.policy.blocked_models),
            "authorised_paid_providers": list(self.policy.authorised_paid_providers),
            "authorised_paid_models": list(self.policy.authorised_paid_models),
        }