#!/usr/bin/env python3
"""
rate_limit_detector.py — Provider-aware HTTP error detection for LIFELINE.

Detects and classifies rate-limit and outage errors from inference providers.
Recognises HTTP 429, 503, 403, Retry-After headers, provider-specific reset
headers, quota exhaustion, temporary throttling, and concurrent request limits.

No LLM dependency — pure deterministic Python.
"""

import time
from datetime import datetime, timezone
from typing import Optional, Dict, Any
from dataclasses import dataclass, field


@dataclass
class RateLimitEvent:
    """A detected rate-limit or outage event."""
    provider_id: str
    model: Optional[str]
    agent_id: str
    http_status: int
    timestamp: str
    retry_after_header: Optional[int] = None
    reset_header: Optional[str] = None
    response_body: str = ""
    is_quota_exhausted: bool = False
    is_temporary: bool = True
    cooldown_seconds: int = 0
    cooldown_until: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "provider_id": self.provider_id,
            "model": self.model,
            "agent_id": self.agent_id,
            "http_status": self.http_status,
            "timestamp": self.timestamp,
            "retry_after_header": self.retry_after_header,
            "reset_header": self.reset_header,
            "response_body": self.response_body,
            "is_quota_exhausted": self.is_quota_exhausted,
            "is_temporary": self.is_temporary,
            "cooldown_seconds": self.cooldown_seconds,
            "cooldown_until": self.cooldown_until,
        }


class RateLimitDetector:
    """
    Detects and classifies rate-limit/outage errors from HTTP responses.

    Responsibilities:
    - Identify HTTP 429 (Too Many Requests), 503 (Service Unavailable), 403 (Forbidden/Quota)
    - Extract Retry-After and provider-specific reset headers
    - Classify as temporary throttling vs quota exhaustion
    - Calculate cooldown duration
    """

    # Headers that indicate rate limiting
    RETRY_AFTER_HEADERS = ("Retry-After", "retry-after")
    RESET_HEADERS = (
        "X-RateLimit-Reset",
        "x-ratelimit-reset",
        "RateLimit-Reset",
        "ratelimit-reset",
    )
    REMAINING_HEADERS = (
        "X-RateLimit-Remaining",
        "x-ratelimit-remaining",
    )
    LIMIT_HEADERS = (
        "X-RateLimit-Limit",
        "x-ratelimit-limit",
    )

    # Default cooldowns (seconds) when no header info is available
    DEFAULT_TEMP_COOLDOWN = 60       # 1 minute for temporary throttling
    DEFAULT_QUOTA_COOLDOWN = 3600    # 1 hour for quota exhaustion
    MAX_COOLDOWN = 86400             # 24 hours max

    # NVIDIA-specific header patterns
    NVIDIA_RESET_HEADERS = ("X-NVIDIA-RateLimit-Reset", "x-nvidia-ratelimit-reset")

    def __init__(self, provider_id: str):
        self.provider_id = provider_id
        self.consecutive_errors = 0
        self.last_event: Optional[RateLimitEvent] = None

    def detect(
        self,
        http_status: int,
        headers: Dict[str, str],
        response_body: str = "",
        agent_id: str = "unknown",
        model: Optional[str] = None,
    ) -> RateLimitEvent:
        """
        Analyze an HTTP response and produce a RateLimitEvent.

        Args:
            http_status: HTTP status code from the provider response
            headers: Response headers (case-insensitive keys)
            response_body: Response body text
            agent_id: ID of the agent that made the request
            model: Model being requested

        Returns:
            RateLimitEvent with classification and cooldown info
        """
        now = datetime.now(timezone.utc).isoformat()
        headers_lower = {k.lower(): v for k, v in headers.items()}

        # Extract retry-after
        retry_after = self._extract_retry_after(headers_lower)

        # Extract reset header
        reset_header = self._extract_reset_header(headers_lower)

        # Classify
        is_quota_exhausted = self._is_quota_exhausted(http_status, headers_lower, response_body)
        is_temporary = not is_quota_exhausted and http_status in (429, 503)

        # Calculate cooldown
        cooldown_seconds = self._calculate_cooldown(
            http_status, retry_after, reset_header, is_quota_exhausted
        )

        cooldown_until = None
        if cooldown_seconds > 0:
            cooldown_dt = datetime.fromtimestamp(
                time.time() + cooldown_seconds, tz=timezone.utc
            )
            cooldown_until = cooldown_dt.isoformat()

        self.consecutive_errors += 1
        event = RateLimitEvent(
            provider_id=self.provider_id,
            model=model,
            agent_id=agent_id,
            http_status=http_status,
            timestamp=now,
            retry_after_header=retry_after,
            reset_header=reset_header,
            response_body=response_body[:2000],  # Truncate to avoid bloating
            is_quota_exhausted=is_quota_exhausted,
            is_temporary=is_temporary,
            cooldown_seconds=cooldown_seconds,
            cooldown_until=cooldown_until,
        )
        self.last_event = event
        return event

    def record_success(self):
        """Reset consecutive error count on successful request."""
        self.consecutive_errors = 0

    def _extract_retry_after(self, headers: Dict[str, str]) -> Optional[int]:
        """Extract Retry-After value in seconds."""
        for header in self.RETRY_AFTER_HEADERS:
            if header in headers:
                try:
                    return int(headers[header])
                except (ValueError, TypeError):
                    # Retry-After could be an HTTP-date; try to parse
                    return self._parse_http_date(headers[header])
        return None

    def _extract_reset_header(self, headers: Dict[str, str]) -> Optional[str]:
        """Extract provider-specific reset header value."""
        for header in self.RESET_HEADERS + self.NVIDIA_RESET_HEADERS:
            if header in headers:
                return headers[header]
        return None

    def _is_quota_exhausted(
        self, http_status: int, headers: Dict[str, str], body: str
    ) -> bool:
        """Determine if the error indicates quota exhaustion (not temporary)."""
        # HTTP 403 often means quota exhausted or auth failure
        if http_status == 403:
            body_lower = body.lower()
            if any(word in body_lower for word in ("quota", "exceeded", "limit", "billing", "insufficient")):
                return True
            # NVIDIA 403 without retry info often means quota
            if self.provider_id == "nvidia" and not self._extract_retry_after(headers):
                return True

        # HTTP 429 with explicit quota language in body
        if http_status == 429:
            body_lower = body.lower()
            if any(word in body_lower for word in ("quota", "exceeded", "daily limit", "monthly limit")):
                return True

        return False

    def _calculate_cooldown(
        self,
        http_status: int,
        retry_after: Optional[int],
        reset_header: Optional[str],
        is_quota_exhausted: bool,
    ) -> int:
        """
        Calculate cooldown duration in seconds.

        Priority:
        1. Retry-After header (provider-specified)
        2. Reset header (absolute time -> delta)
        3. Default based on error type (quota vs temporary)
        """
        if retry_after is not None and retry_after > 0:
            return min(retry_after, self.MAX_COOLDOWN)

        if reset_header:
            reset_delta = self._parse_reset_to_seconds(reset_header)
            if reset_delta is not None and reset_delta > 0:
                return min(reset_delta, self.MAX_COOLDOWN)

        if is_quota_exhausted:
            return self.DEFAULT_QUOTA_COOLDOWN

        if http_status == 429:
            return self.DEFAULT_TEMP_COOLDOWN

        if http_status == 503:
            return self.DEFAULT_TEMP_COOLDOWN

        if http_status == 403:
            return self.DEFAULT_TEMP_COOLDOWN

        return self.DEFAULT_TEMP_COOLDOWN

    @staticmethod
    def _parse_http_date(date_str: str) -> Optional[int]:
        """Parse an HTTP-date header value to seconds from now."""
        try:
            # Try common formats
            from email.utils import parsedate_to_datetime
            dt = parsedate_to_datetime(date_str)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            delta = (dt - datetime.now(timezone.utc)).total_seconds()
            return max(0, int(delta))
        except Exception:
            return None

    @staticmethod
    def _parse_reset_to_seconds(reset_header: str) -> Optional[int]:
        """Parse a reset header to seconds from now."""
        try:
            # Could be Unix timestamp or ISO 8601
            val = reset_header.strip()
            if val.isdigit():
                # Unix timestamp
                reset_dt = datetime.fromtimestamp(int(val), tz=timezone.utc)
            else:
                # ISO 8601
                reset_dt = datetime.fromisoformat(val.replace("Z", "+00:00"))
            delta = (reset_dt - datetime.now(timezone.utc)).total_seconds()
            return max(0, int(delta))
        except Exception:
            return None


# Convenience: detect from urllib.error.HTTPError
def detect_from_http_error(
    detector: RateLimitDetector,
    error,
    agent_id: str = "unknown",
    model: Optional[str] = None,
) -> RateLimitEvent:
    """Create a RateLimitEvent from a urllib HTTPError."""
    headers = dict(error.headers)
    body = ""
    try:
        body = error.read().decode("utf-8", errors="replace")
    except Exception:
        pass
    return detector.detect(
        http_status=error.code,
        headers=headers,
        response_body=body,
        agent_id=agent_id,
        model=model,
    )