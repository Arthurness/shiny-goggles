#!/usr/bin/env python3
"""
capability_matcher.py — Capability-aware model matching for LIFELINE Stage 4.

Compares model capabilities against task requirements and scores compatibility.
Flags when a fallback model might be inferior for critical tasks.
"""

from typing import Any, Dict, List, Optional
from dataclasses import dataclass


# Known model capabilities (from provider configurations)
MODEL_CAPABILITIES: dict[str, List[str]] = {
    "nvidia/nemotron-3-ultra-550b-a55b": [
        "chat", "completion", "coding", "reasoning", "analysis",
        "multilingual", "long_context",
    ],
}


@dataclass
class CapabilityMatch:
    """Result of matching a model to task requirements."""
    provider_id: str
    model: str
    compatibility_score: float  # 0.0 to 1.0
    meets_requirements: bool
    missing_capabilities: List[str]
    is_inferior: bool  # True if model is notably less capable than required


class CapabilityMatcher:
    """
    Matches models to task requirements based on capabilities.

    Responsibilities:
    - Compare model capabilities against task requirements
    - Score compatibility (0.0 to 1.0)
    - Flag when fallback model is inferior for critical tasks
    - Suggest best available model for a task
    """

    def __init__(self, model_capabilities: Optional[dict[str, List[str]]] = None):
        self._capabilities = model_capabilities or MODEL_CAPABILITIES

    def register_model_capabilities(self, model: str, capabilities: List[str]):
        """Register capabilities for a model."""
        self._capabilities[model] = list(capabilities)

    def get_model_capabilities(self, model: str) -> List[str]:
        """Get known capabilities for a model."""
        return self._capabilities.get(model, [])

    def match(
        self,
        provider_id: str,
        model: str,
        required_capabilities: List[str],
    ) -> CapabilityMatch:
        """
        Match a model against required capabilities.

        Args:
            provider_id: Provider offering the model
            model: Model identifier
            required_capabilities: Capabilities the task requires

        Returns:
            CapabilityMatch with score and assessment
        """
        model_caps = set(self.get_model_capabilities(model))
        required = set(required_capabilities)

        if not required:
            # No requirements — any model is acceptable
            return CapabilityMatch(
                provider_id=provider_id,
                model=model,
                compatibility_score=1.0,
                meets_requirements=True,
                missing_capabilities=[],
                is_inferior=False,
            )

        matched = model_caps & required
        missing = required - model_caps

        # Compatibility score: fraction of required capabilities met
        compatibility_score = len(matched) / len(required)

        meets_requirements = len(missing) == 0

        # A model is "inferior" if it meets less than 70% of required capabilities
        # or misses critical capabilities like "coding" or "reasoning"
        critical_caps = {"coding", "reasoning", "analysis"}
        misses_critical = bool(missing & critical_caps)
        is_inferior = (compatibility_score < 0.7) or misses_critical

        return CapabilityMatch(
            provider_id=provider_id,
            model=model,
            compatibility_score=round(compatibility_score, 2),
            meets_requirements=meets_requirements,
            missing_capabilities=sorted(missing),
            is_inferior=is_inferior,
        )

    def rank_providers(
        self,
        providers: List[Dict[str, Any]],
        required_capabilities: List[str],
    ) -> List[Dict[str, Any]]:
        """
        Rank providers by capability match for required capabilities.

        Args:
            providers: List of provider dicts (from ProviderRegistry.get_available_providers)
            required_capabilities: Capabilities the task requires

        Returns:
            Providers sorted by compatibility score (highest first),
            each with added match information.
        """
        ranked = []
        for provider in providers:
            for model in provider.get("models", []):
                match = self.match(
                    provider["provider_id"],
                    model,
                    required_capabilities,
                )
                ranked.append({
                    **provider,
                    "model": model,
                    "compatibility_score": match.compatibility_score,
                    "meets_requirements": match.meets_requirements,
                    "missing_capabilities": match.missing_capabilities,
                    "is_inferior": match.is_inferior,
                })

        # Sort: meets_requirements first, then by compatibility_score desc, then priority desc
        ranked.sort(key=lambda p: (
            -1 if p["meets_requirements"] else 0,
            -p["compatibility_score"],
            -p.get("priority", 0),
        ))

        return ranked

    def select_best(
        self,
        providers: List[Dict[str, Any]],
        required_capabilities: List[str],
        allow_inferior_fallback: bool = False,
    ) -> Optional[Dict[str, Any]]:
        """
        Select the best provider/model for a task.

        Args:
            providers: List of available providers
            required_capabilities: Capabilities the task requires
            allow_inferior_fallback: If True, allow selecting an inferior model
                                     as fallback (with warning). If False,
                                     only return models that meet requirements.

        Returns:
            Best provider/model dict, or None if no suitable option.
        """
        ranked = self.rank_providers(providers, required_capabilities)

        for candidate in ranked:
            if candidate["meets_requirements"]:
                return candidate
            if allow_inferior_fallback and not candidate["is_inferior"]:
                return candidate

        # If allow_inferior_fallback, return the best available even if inferior
        if allow_inferior_fallback and ranked:
            return ranked[0]

        return None

    def is_model_inferior_for_task(
        self,
        model: str,
        required_capabilities: List[str],
    ) -> Dict[str, Any]:
        """
        Check if a model would be inferior for a given task.

        Useful for deciding whether to silently substitute or warn.
        """
        match = self.match("unknown", model, required_capabilities)
        return {
            "model": model,
            "compatibility_score": match.compatibility_score,
            "meets_requirements": match.meets_requirements,
            "is_inferior": match.is_inferior,
            "missing_capabilities": match.missing_capabilities,
            "recommendation": (
                "suitable" if match.meets_requirements else
                "inferior_fallback_only" if not match.is_inferior else
                "not_recommended"
            ),
        }