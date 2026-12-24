#!/usr/bin/env python3
"""
provider_registry.py — Inference Provider Registry for LIFELINE Stage 4.

Maintains a registry of inference providers configured across all ARTHURCORP agents.
Tracks provider identifier, models, endpoint, auth status, capabilities, health,
rate-limit status, and usage information.

Does NOT expose API keys. Only uses genuinely configured providers.
"""

import json
import os
import threading
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field


@dataclass
class ProviderConfig:
    """Configuration for a single inference provider."""
    provider_id: str
    name: str
    endpoint: str
    models: List[str]
    auth_configured: bool
    capabilities: List[str]
    priority: int = 10


@dataclass
class ProviderStatus:
    """Current runtime status of a provider."""
    provider_id: str
    health: str  # healthy, rate_limited, quota_exhausted, unavailable, circuit_open
    rate_limit_remaining: Optional[int] = None
    rate_limit_reset_at: Optional[str] = None
    rate_limit_limit: Optional[int] = None
    rate_limit_window_seconds: Optional[int] = None
    last_success: Optional[str] = None
    last_failure: Optional[str] = None
    cooldown_until: Optional[str] = None
    usage_today: int = 0


class ProviderRegistry:
    """
    Registry of inference providers configured across ARTHURCORP agents.

    Responsibilities:
    - Load provider configs from existing agent configurations (models.json, bridge configs)
    - Track current health and rate-limit status per provider
    - Never expose API keys
    - Only use genuinely configured providers (no invented models)
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._configs: dict[str, ProviderConfig] = {}
        self._status: dict[str, ProviderStatus] = {}
        self._load_from_configs()

    def _load_from_configs(self):
        """Load provider configs from existing agent configuration files."""
        # Load from Pi models.json (source of truth for NVIDIA config)
        models_json_paths = [
            "/data/data/ai.antigem/files/home/.pi/agent/models.json",
            os.path.expanduser("~/.pi/agent/models.json"),
            os.path.expanduser("~/ai-workspace/models.json"),
        ]

        for path in models_json_paths:
            try:
                with open(path, "r") as f:
                    data = json.load(f)
                providers = data.get("providers", {})
                for provider_id, provider_data in providers.items():
                    models = []
                    for m in provider_data.get("models", []):
                        if isinstance(m, dict):
                            models.append(m.get("id", m))
                        elif isinstance(m, str):
                            models.append(m)

                    config = ProviderConfig(
                        provider_id=provider_id,
                        name=provider_data.get("name", provider_id.title()),
                        endpoint=provider_data.get("baseUrl", provider_data.get("endpoint", "")),
                        models=models,
                        auth_configured=bool(provider_data.get("apiKey")),
                        capabilities=provider_data.get("capabilities", ["chat", "completion"]),
                        priority=provider_data.get("priority", 10),
                    )
                    self._configs[provider_id] = config
                    self._status[provider_id] = ProviderStatus(
                        provider_id=provider_id,
                        health="unknown",
                    )
                break  # Use first valid config source
            except Exception:
                continue

        # If no config found, register nothing (no invented providers)
        if not self._configs:
            # No providers configured — this is valid state
            pass

    def register_provider(self, config: ProviderConfig):
        """Register a provider programmatically."""
        with self._lock:
            self._configs[config.provider_id] = config
            self._status[config.provider_id] = ProviderStatus(
                provider_id=config.provider_id,
                health="unknown",
            )

    def list_providers(self) -> List[Dict[str, Any]]:
        """Get all registered providers with current status."""
        with self._lock:
            result = []
            for provider_id, config in self._configs.items():
                status = self._status.get(provider_id, ProviderStatus(provider_id=provider_id, health="unknown"))
                result.append({
                    "provider_id": config.provider_id,
                    "name": config.name,
                    "endpoint": config.endpoint,
                    "models": config.models,
                    "auth_configured": config.auth_configured,
                    "capabilities": config.capabilities,
                    "priority": config.priority,
                    "health": status.health,
                    "rate_limit_status": {
                        "remaining": status.rate_limit_remaining,
                        "reset_at": status.rate_limit_reset_at,
                        "limit": status.rate_limit_limit,
                        "window_seconds": status.rate_limit_window_seconds,
                    } if status.rate_limit_limit is not None else None,
                    "last_success": status.last_success,
                    "last_failure": status.last_failure,
                    "cooldown_until": status.cooldown_until,
                    "usage_today": status.usage_today,
                })
            return sorted(result, key=lambda p: -p["priority"])

    def get_provider(self, provider_id: str) -> Optional[Dict[str, Any]]:
        """Get single provider with current status."""
        with self._lock:
            config = self._configs.get(provider_id)
            if not config:
                return None
            status = self._status.get(provider_id, ProviderStatus(provider_id=provider_id, health="unknown"))
            return {
                "provider_id": config.provider_id,
                "name": config.name,
                "endpoint": config.endpoint,
                "models": config.models,
                "auth_configured": config.auth_configured,
                "capabilities": config.capabilities,
                "priority": config.priority,
                "health": status.health,
                "rate_limit_status": {
                    "remaining": status.rate_limit_remaining,
                    "reset_at": status.rate_limit_reset_at,
                    "limit": status.rate_limit_limit,
                    "window_seconds": status.rate_limit_window_seconds,
                } if status.rate_limit_limit is not None else None,
                "last_success": status.last_success,
                "last_failure": status.last_failure,
                "cooldown_until": status.cooldown_until,
                "usage_today": status.usage_today,
            }

    def get_provider_config(self, provider_id: str) -> Optional[ProviderConfig]:
        """Get raw provider config (no status)."""
        return self._configs.get(provider_id)

    def update_status(self, provider_id: str, **kwargs):
        """Update runtime status for a provider."""
        with self._lock:
            if provider_id not in self._status:
                self._status[provider_id] = ProviderStatus(provider_id=provider_id, health="unknown")
            status = self._status[provider_id]
            for key, value in kwargs.items():
                if hasattr(status, key):
                    setattr(status, key, value)

    def record_success(self, provider_id: str):
        """Record a successful request to a provider."""
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            if provider_id not in self._status:
                self._status[provider_id] = ProviderStatus(provider_id=provider_id, health="healthy")
            status = self._status[provider_id]
            status.health = "healthy"
            status.last_success = now
            status.cooldown_until = None
            status.usage_today += 1

    def record_failure(
        self,
        provider_id: str,
        health: str,
        cooldown_until: Optional[str] = None,
    ):
        """Record a failure for a provider."""
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            if provider_id not in self._status:
                self._status[provider_id] = ProviderStatus(provider_id=provider_id, health=health)
            status = self._status[provider_id]
            status.health = health
            status.last_failure = now
            if cooldown_until:
                status.cooldown_until = cooldown_until

    def get_available_providers(
        self,
        required_capabilities: Optional[List[str]] = None,
        exclude_rate_limited: bool = True,
    ) -> List[Dict[str, Any]]:
        """Get providers that are available for inference."""
        with self._lock:
            available = []
            for provider_id, config in self._configs.items():
                status = self._status.get(provider_id, ProviderStatus(provider_id=provider_id, health="unknown"))

                # Skip rate-limited/unavailable providers if requested
                if exclude_rate_limited and status.health in ("rate_limited", "quota_exhausted", "unavailable", "circuit_open"):
                    continue

                # Skip providers without auth
                if not config.auth_configured:
                    continue

                # Check capabilities
                if required_capabilities:
                    caps = set(config.capabilities)
                    required = set(required_capabilities)
                    if not required.issubset(caps):
                        continue

                available.append({
                    "provider_id": config.provider_id,
                    "name": config.name,
                    "endpoint": config.endpoint,
                    "models": config.models,
                    "capabilities": config.capabilities,
                    "priority": config.priority,
                    "health": status.health,
                })
            return sorted(available, key=lambda p: -p["priority"])

    def get_provider_count(self) -> int:
        """Get total number of registered providers."""
        return len(self._configs)

    def get_healthy_count(self) -> int:
        """Get number of healthy providers."""
        with self._lock:
            return sum(1 for s in self._status.values() if s.health == "healthy")

    def to_dict(self) -> Dict[str, Any]:
        """Export registry as dict (no API keys)."""
        with self._lock:
            return {
                "total_providers": len(self._configs),
                "providers": [
                    {
                        "provider_id": p.provider_id,
                        "name": p.name,
                        "endpoint": p.endpoint,
                        "models": p.models,
                        "auth_configured": p.auth_configured,
                        "capabilities": p.capabilities,
                        "priority": p.priority,
                    }
                    for p in self._configs.values()
                ],
            }