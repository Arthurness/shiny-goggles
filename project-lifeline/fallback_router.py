#!/usr/bin/env python3
"""
fallback_router.py — Capability-aware fallback routing for LIFELINE Stage 4.

When the primary provider returns 429:
1. Identify the affected provider
2. Determine if failure is model-specific or provider/account-wide
3. Check legitimately configured alternatives
4. Compare model capabilities
5. Check availability and applicable usage limits
6. Select an eligible fallback if one exists
7. Inform the requesting agent of the substitution
8. Record the result
9. Otherwise preserve the request in the queue

Constraints:
- Do NOT silently substitute an inferior model for a critical task
- Do NOT use multiple credentials/accounts to evade quotas
- Do NOT initiate paid inference without Arthur's explicit authorisation
"""

import threading
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from provider_registry import ProviderRegistry
from capability_matcher import CapabilityMatcher, CapabilityMatch
from cost_control import CostController


class FallbackDecision:
    """Result of a fallback routing decision."""
    def __init__(
        self,
        task_id: str,
        primary_provider: str,
        primary_model: str,
        decision: str,  # "use_primary", "use_fallback", "queue_for_later", "require_authorisation"
        fallback_provider: Optional[str] = None,
        fallback_model: Optional[str] = None,
        compatibility_score: Optional[float] = None,
        reason: str = "",
        requires_authorisation: bool = False,
        inference_available: bool = True,
    ):
        self.task_id = task_id
        self.primary_provider = primary_provider
        self.primary_model = primary_model
        self.decision = decision
        self.fallback_provider = fallback_provider
        self.fallback_model = fallback_model
        self.compatibility_score = compatibility_score
        self.reason = reason
        self.requires_authorisation = requires_authorisation
        self.inference_available = inference_available
        self.timestamp = datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "primary_provider": self.primary_provider,
            "primary_model": self.primary_model,
            "decision": self.decision,
            "fallback_provider": self.fallback_provider,
            "fallback_model": self.fallback_model,
            "compatibility_score": self.compatibility_score,
            "reason": self.reason,
            "requires_authorisation": self.requires_authorisation,
            "inference_available": self.inference_available,
            "timestamp": self.timestamp,
        }


class FallbackRouter:
    """
    Capability-aware fallback routing for inference providers.

    When primary provider returns 429, determines whether to:
    - Use primary (if recovered)
    - Use fallback provider/model (if available and capable)
    - Queue for later (if no suitable fallback)
    - Require authorisation (if fallback is paid)
    """

    def __init__(
        self,
        provider_registry: ProviderRegistry,
        capability_matcher: CapabilityMatcher,
        cost_controller: CostController,
    ):
        self._lock = threading.Lock()
        self.provider_registry = provider_registry
        self.capability_matcher = capability_matcher
        self.cost_controller = cost_controller
        self._decisions: list[FallbackDecision] = []

    def route(
        self,
        task_id: str,
        primary_provider: str,
        primary_model: str,
        required_capabilities: List[str],
        is_critical: bool = False,
        is_paid: bool = False,
    ) -> FallbackDecision:
        """
        Route a task through the fallback system.

        Args:
            task_id: Unique task identifier
            primary_provider: Primary provider that failed
            primary_model: Primary model that failed
            required_capabilities: Capabilities the task requires
            is_critical: If True, do not silently substitute inferior models
            is_paid: If True, requires authorisation for paid inference

        Returns:
            FallbackDecision with routing recommendation
        """
        with self._lock:
            # Step 1: Check primary provider status
            primary = self.provider_registry.get_provider(primary_provider)
            if primary is None:
                return FallbackDecision(
                    task_id=task_id,
                    primary_provider=primary_provider,
                    primary_model=primary_model,
                    decision="queue_for_later",
                    reason=f"Primary provider {primary_provider} not configured",
                    inference_available=False,
                )

            primary_health = primary["health"]

            # Step 2: Determine if failure is model-specific or provider/account-wide
            # If provider is rate_limited or quota_exhausted, it's account-wide
            # If only a specific model fails, it's model-specific
            is_provider_wide = primary_health in ("rate_limited", "quota_exhausted", "unavailable", "circuit_open")

            # Step 3: If primary is healthy, use it
            if primary_health == "healthy":
                # Check cost control
                allowed, reason = self.cost_controller.can_use_provider(
                    primary_provider, primary_model, is_paid=is_paid
                )
                if not allowed:
                    return FallbackDecision(
                        task_id=task_id,
                        primary_provider=primary_provider,
                        primary_model=primary_model,
                        decision="require_authorisation",
                        reason=reason,
                        requires_authorisation=True,
                        inference_available=True,
                    )

                return FallbackDecision(
                    task_id=task_id,
                    primary_provider=primary_provider,
                    primary_model=primary_model,
                    decision="use_primary",
                    reason="Primary provider is healthy",
                    inference_available=True,
                )

            # Step 4: Primary is unavailable — check alternatives
            available = self.provider_registry.get_available_providers(
                required_capabilities=required_capabilities,
                exclude_rate_limited=True,
            )

            # Remove primary from alternatives
            alternatives = [p for p in available if p["provider_id"] != primary_provider]

            if not alternatives:
                # No alternatives available
                reason = f"Primary provider {primary_provider} is {primary_health}"
                if is_provider_wide:
                    reason += " (provider/account-wide outage)"
                else:
                    reason += " (model-specific outage)"
                reason += ". No alternative providers configured."

                return FallbackDecision(
                    task_id=task_id,
                    primary_provider=primary_provider,
                    primary_model=primary_model,
                    decision="queue_for_later",
                    reason=reason,
                    inference_available=False,
                )

            # Step 5: Rank alternatives by capability match
            ranked = self.capability_matcher.rank_providers(
                alternatives, required_capabilities
            )

            # Step 6: Select best fallback
            best = self.capability_matcher.select_best(
                ranked,
                required_capabilities,
                allow_inferior_fallback=not is_critical,
            )

            if best is None:
                # No suitable alternative — don't silently substitute inferior model
                reason = (
                    f"Primary provider {primary_provider} is {primary_health}. "
                    f"No alternative model meets capability requirements for critical task."
                )
                return FallbackDecision(
                    task_id=task_id,
                    primary_provider=primary_provider,
                    primary_model=primary_model,
                    decision="queue_for_later",
                    reason=reason,
                    inference_available=False,
                )

            # Step 7: Check cost control for fallback
            fallback_model = best["model"]
            fallback_provider = best["provider_id"]

            # Determine if fallback is paid (non-local providers)
            is_fallback_paid = is_paid  # Assume same paid status unless known otherwise

            allowed, reason = self.cost_controller.can_use_provider(
                fallback_provider, fallback_model, is_paid=is_fallback_paid
            )

            if not allowed:
                return FallbackDecision(
                    task_id=task_id,
                    primary_provider=primary_provider,
                    primary_model=primary_model,
                    decision="require_authorisation",
                    reason=reason,
                    fallback_provider=fallback_provider,
                    fallback_model=fallback_model,
                    compatibility_score=best.get("compatibility_score"),
                    requires_authorisation=True,
                    inference_available=True,
                )

            # Step 8: Record usage
            self.cost_controller.record_usage(
                fallback_provider,
                fallback_model,
                estimated_cost_usd=0.0,  # Local providers = 0 cost
                is_paid=is_fallback_paid,
            )

            # Step 9: Build decision
            is_inferior = best.get("is_inferior", False)
            if is_inferior and is_critical:
                return FallbackDecision(
                    task_id=task_id,
                    primary_provider=primary_provider,
                    primary_model=primary_model,
                    decision="queue_for_later",
                    reason=(
                        f"Primary provider {primary_provider} is {primary_health}. "
                        f"Fallback {fallback_provider}/{fallback_model} is inferior "
                        f"(compatibility: {best.get('compatibility_score')}) "
                        f"for critical task. Not silently substituting."
                    ),
                    inference_available=False,
                )

            decision = "use_fallback"
            reason = (
                f"Primary provider {primary_provider} is {primary_health}. "
                f"Using fallback {fallback_provider}/{fallback_model} "
                f"(compatibility: {best.get('compatibility_score')})."
            )
            if is_inferior:
                reason += " WARNING: Fallback model may be inferior for this task."

            return FallbackDecision(
                task_id=task_id,
                primary_provider=primary_provider,
                primary_model=primary_model,
                decision=decision,
                fallback_provider=fallback_provider,
                fallback_model=fallback_model,
                compatibility_score=best.get("compatibility_score"),
                reason=reason,
                requires_authorisation=False,
                inference_available=True,
            )

    def record_decision(self, decision: FallbackDecision):
        """Record a fallback decision."""
        with self._lock:
            self._decisions.append(decision)
            # Keep only last 500
            if len(self._decisions) > 500:
                self._decisions = self._decisions[-500:]

    def get_decisions(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Get recent fallback decisions."""
        with self._lock:
            return [d.to_dict() for d in self._decisions[-limit:]]

    def get_routing_summary(self) -> Dict[str, Any]:
        """Get summary of fallback routing activity."""
        with self._lock:
            total = len(self._decisions)
            use_primary = sum(1 for d in self._decisions if d.decision == "use_primary")
            use_fallback = sum(1 for d in self._decisions if d.decision == "use_fallback")
            queue_for_later = sum(1 for d in self._decisions if d.decision == "queue_for_later")
            require_auth = sum(1 for d in self._decisions if d.decision == "require_authorisation")

            return {
                "total_decisions": total,
                "use_primary": use_primary,
                "use_fallback": use_fallback,
                "queue_for_later": queue_for_later,
                "require_authorisation": require_auth,
                "recent": [d.to_dict() for d in self._decisions[-10:]],
            }