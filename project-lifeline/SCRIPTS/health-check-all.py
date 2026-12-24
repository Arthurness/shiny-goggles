#!/usr/bin/env python3
"""
health-check-all.py — LIFELINE Stage 5 Workshop Integration (OpenCode)

Health-check script for the LIFELINE supervisor. Monitors all ARTHURCORP services
and reports their status as a JSON report.

No LLM dependency — pure deterministic Python using standard library only.
"""

import json
import socket
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone
from typing import Any, Dict, List

SERVICES: List[Dict[str, Any]] = [
    {
        "name": "OpenCode Server",
        "url": "http://127.0.0.1:4096/",
        "method": "GET",
        "timeout": 5,
    },
    {
        "name": "OpenCode Bridge",
        "url": "http://127.0.0.1:4100/.well-known/agent-card.json",
        "method": "GET",
        "timeout": 5,
    },
    {
        "name": "Aider Bridge",
        "url": "http://127.0.0.1:4101/.well-known/agent-card.json",
        "method": "GET",
        "timeout": 5,
    },
    {
        "name": "Pi Bridge",
        "url": "http://127.0.0.1:4102/.well-known/agent-card.json",
        "method": "GET",
        "timeout": 5,
    },
    {
        "name": "DeepSeek Bridge",
        "url": "http://127.0.0.1:4103/.well-known/agent-card.json",
        "method": "GET",
        "timeout": 5,
    },
    {
        "name": "LIFELINE Supervisor",
        "url": "http://127.0.0.1:4104/health",
        "method": "GET",
        "timeout": 5,
    },
    {
        "name": "Control Centre",
        "url": "http://127.0.0.1:4110/",
        "method": "GET",
        "timeout": 5,
    },
]


def check_service(service: Dict[str, Any]) -> Dict[str, Any]:
    """Check a single service and return its status."""
    name = service["name"]
    url = service["url"]
    timeout = service.get("timeout", 5)
    start = time.time()

    try:
        req = urllib.request.Request(url, method=service.get("method", "GET"))
        with urllib.request.urlopen(req, timeout=timeout) as response:
            latency_ms = round((time.time() - start) * 1000, 2)
            body = response.read().decode("utf-8", errors="replace")
            return {
                "name": name,
                "url": url,
                "status": "online",
                "http_status": response.status,
                "latency_ms": latency_ms,
                "response_preview": body[:200],
                "error": None,
            }
    except urllib.error.HTTPError as e:
        latency_ms = round((time.time() - start) * 1000, 2)
        return {
            "name": name,
            "url": url,
            "status": "online",
            "http_status": e.code,
            "latency_ms": latency_ms,
            "response_preview": str(e)[:200],
            "error": f"HTTP {e.code}",
        }
    except urllib.error.URLError as e:
        latency_ms = round((time.time() - start) * 1000, 2)
        return {
            "name": name,
            "url": url,
            "status": "offline",
            "http_status": None,
            "latency_ms": latency_ms,
            "response_preview": None,
            "error": str(e),
        }
    except Exception as e:
        latency_ms = round((time.time() - start) * 1000, 2)
        return {
            "name": name,
            "url": url,
            "status": "offline",
            "http_status": None,
            "latency_ms": latency_ms,
            "response_preview": None,
            "error": str(e),
        }


def main() -> int:
    """Check all services and print a JSON report."""
    results: List[Dict[str, Any]] = []
    all_healthy = True

    for service in SERVICES:
        result = check_service(service)
        results.append(result)
        if result["status"] != "online" or (result["http_status"] is not None and result["http_status"] >= 500):
            all_healthy = False

    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "overall_status": "healthy" if all_healthy else "degraded",
        "services": results,
    }

    print(json.dumps(report, indent=2))
    return 0 if all_healthy else 1


if __name__ == "__main__":
    exit(main())
