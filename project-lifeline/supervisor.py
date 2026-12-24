#!/usr/bin/env python3
"""
LIFELINE Supervisor — Independent Local Recovery System
Port 4104 — ARTHURCORP PROJECT LIFELINE Stage 1

Runs independently of Hermes and all external AI inference providers.
"""

import os
import sys
import json
import sqlite3
import threading
import time
import uuid
import logging
import signal
import socket
import subprocess
import urllib.request
import urllib.error
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from contextlib import contextmanager

# ─── Stage 2: Rate-limit resilience components ────────────────────────────────
from rate_limit_detector import RateLimitDetector, detect_from_http_error
from circuit_breaker import CircuitBreaker, CircuitBreakerConfig, CircuitState
from retry_scheduler import RetryScheduler
from recovery_detector import RecoveryDetector, RecoveryProbe
from safe_recovery import SafeRecoveryManager, TaskClassification
# ─── Stage 4: Fallback routing components ─────────────────────────────────────
from provider_registry import ProviderRegistry
from capability_matcher import CapabilityMatcher
from cost_control import CostController, CostControlPolicy
from fallback_router import FallbackRouter, FallbackDecision
from fallback_reporting import FallbackReporter

# ─── Configuration ────────────────────────────────────────────────────────────

WORKSPACE = Path(os.path.expanduser("~/ai-workspace"))
LIFELINE_DIR = WORKSPACE / "project-lifeline"
DB_PATH = LIFELINE_DIR / "lifeline.db"
LOG_DIR = LIFELINE_DIR / "logs"
PID_FILE = LIFELINE_DIR / "supervisor.pid"
HOST = "127.0.0.1"
PORT = 4104
VERSION = "1.0.0"

# Agent bridges to monitor
BRIDGES = {
    "opencode": {"port": 4100, "name": "OpenCode", "url": "http://127.0.0.1:4100"},
    "aider": {"port": 4101, "name": "Aider", "url": "http://127.0.0.1:4101"},
    "pi": {"port": 4102, "name": "Pi", "url": "http://127.0.0.1:4102"},
    "deepseek": {"port": 4103, "name": "DeepSeek Harness", "url": "http://127.0.0.1:4103"},
}

# Provider registry (initially only NVIDIA)
PROVIDERS = {
    "nvidia": {
        "provider_id": "nvidia",
        "name": "NVIDIA NIM",
        "endpoint": "https://integrate.api.nvidia.com/v1",
        "models": ["nvidia/nemotron-3-ultra-550b-a55b"],
        "auth_configured": True,
        "capabilities": ["chat", "completion"],
        "priority": 10,
    }
}

# ─── Logging Setup ────────────────────────────────────────────────────────────

LOG_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    handlers=[
        logging.FileHandler(LOG_DIR / "supervisor.log"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("lifeline.supervisor")

# ─── Database Schema & Management ─────────────────────────────────────────────

SCHEMA = """
-- Providers table
CREATE TABLE IF NOT EXISTS providers (
    provider_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    endpoint TEXT NOT NULL,
    models TEXT NOT NULL,
    auth_configured BOOLEAN DEFAULT FALSE,
    capabilities TEXT NOT NULL,
    priority INTEGER DEFAULT 10,
    health TEXT DEFAULT 'unknown',
    rate_limit_remaining INTEGER,
    rate_limit_reset_at TIMESTAMP,
    rate_limit_limit INTEGER,
    rate_limit_window_seconds INTEGER,
    last_success TIMESTAMP,
    last_failure TIMESTAMP,
    cooldown_until TIMESTAMP,
    usage_today INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Rate limit events
CREATE TABLE IF NOT EXISTS rate_limit_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    provider_id TEXT NOT NULL,
    model TEXT,
    agent_id TEXT,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    http_status INTEGER,
    retry_after_header INTEGER,
    reset_header TEXT,
    response_body TEXT,
    is_quota_exhausted BOOLEAN DEFAULT FALSE,
    FOREIGN KEY (provider_id) REFERENCES providers(provider_id)
);

-- Tasks table
CREATE TABLE IF NOT EXISTS tasks (
    task_id TEXT PRIMARY KEY,
    agent_id TEXT NOT NULL,
    project_id TEXT NOT NULL,
    description TEXT NOT NULL,
    priority TEXT DEFAULT 'normal',
    payload TEXT NOT NULL,
    status TEXT DEFAULT 'queued',
    checkpoint TEXT,
    files_modified TEXT,
    pending_actions TEXT,
    failure_reason TEXT,
    recovery_status TEXT DEFAULT 'not_needed',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    last_checkpoint_at TIMESTAMP,
    retry_count INTEGER DEFAULT 0,
    max_retries INTEGER DEFAULT 3,
    version INTEGER DEFAULT 1
);

-- Fallback decisions
CREATE TABLE IF NOT EXISTS fallback_decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL,
    primary_provider TEXT NOT NULL,
    fallback_provider TEXT NOT NULL,
    fallback_model TEXT NOT NULL,
    reason TEXT NOT NULL,
    authorised_by TEXT,
    capability_match_score REAL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Incidents table
CREATE TABLE IF NOT EXISTS incidents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    type TEXT NOT NULL,
    severity TEXT NOT NULL,
    provider_id TEXT,
    agent_id TEXT,
    description TEXT NOT NULL,
    details TEXT,
    recovery_action TEXT,
    resolved BOOLEAN DEFAULT FALSE,
    resolved_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Supervisor state (single row)
CREATE TABLE IF NOT EXISTS supervisor_state (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    status TEXT NOT NULL,
    pid INTEGER,
    started_at TIMESTAMP,
    last_heartbeat TIMESTAMP,
    degraded_mode BOOLEAN DEFAULT FALSE,
    degraded_reason TEXT,
    version TEXT
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_tasks_agent_status ON tasks(agent_id, status);
CREATE INDEX IF NOT EXISTS idx_tasks_project ON tasks(project_id);
CREATE INDEX IF NOT EXISTS idx_rate_limit_events_provider_time ON rate_limit_events(provider_id, timestamp);
CREATE INDEX IF NOT EXISTS idx_incidents_type_time ON incidents(type, created_at);
"""


class Database:
    """Thread-safe SQLite database with WAL mode."""

    def __init__(self, path: Path):
        self.path = path
        self._local = threading.local()
        self._init_db()

    def _init_db(self):
        """Initialize database with WAL mode and schema."""
        with self._get_conn() as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute("PRAGMA busy_timeout=5000")
            conn.executescript(SCHEMA)
            self._init_providers(conn)
            self._init_supervisor_state(conn)
            conn.commit()

    def _init_providers(self, conn: sqlite3.Connection):
        """Insert initial providers if not present."""
        for provider in PROVIDERS.values():
            conn.execute(
                """
                INSERT OR IGNORE INTO providers 
                (provider_id, name, endpoint, models, auth_configured, capabilities, priority, health)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    provider["provider_id"],
                    provider["name"],
                    provider["endpoint"],
                    json.dumps(provider["models"]),
                    provider["auth_configured"],
                    json.dumps(provider["capabilities"]),
                    provider["priority"],
                    "unknown",
                ),
            )

    def _init_supervisor_state(self, conn: sqlite3.Connection):
        """Initialize supervisor state row."""
        conn.execute(
            """
            INSERT OR IGNORE INTO supervisor_state (id, status, pid, started_at, version)
            VALUES (1, 'stopped', NULL, NULL, ?)
            """,
            (VERSION,),
        )

    @contextmanager
    def _get_conn(self):
        """Get thread-local database connection."""
        if not hasattr(self._local, "conn") or self._local.conn is None:
            self._local.conn = sqlite3.connect(
                self.path, check_same_thread=False, timeout=10
            )
            self._local.conn.row_factory = sqlite3.Row
        try:
            yield self._local.conn
        except Exception:
            self._local.conn.rollback()
            raise

    def execute(self, query: str, params: Tuple = ()) -> sqlite3.Cursor:
        with self._get_conn() as conn:
            cursor = conn.execute(query, params)
            conn.commit()
            return cursor

    def fetchone(self, query: str, params: Tuple = ()) -> Optional[sqlite3.Row]:
        with self._get_conn() as conn:
            return conn.execute(query, params).fetchone()

    def fetchall(self, query: str, params: Tuple = ()) -> List[sqlite3.Row]:
        with self._get_conn() as conn:
            return conn.execute(query, params).fetchall()


# ─── Provider Health & Rate-Limit Tracking ────────────────────────────────────

class ProviderManager:
    """Manages provider registry, health checks, and rate-limit tracking."""

    def __init__(self, db: Database):
        self.db = db
        self._lock = threading.Lock()
        # Stage 2: Rate-limit resilience components
        self._detectors: dict[str, RateLimitDetector] = {}
        self._circuit_breakers: dict[str, CircuitBreaker] = {}
        self._retry_scheduler = RetryScheduler()
        self._recovery_detector = RecoveryDetector()
        # Register callback to re-enable queue processing on recovery
        self._recovery_detector.register_recovery_callback(self._on_provider_recovered)

    def list_providers(self) -> List[Dict]:
        """Get all providers with current status."""
        rows = self.db.fetchall("SELECT * FROM providers ORDER BY priority")
        return [self._row_to_provider(r) for r in rows]

    def get_provider(self, provider_id: str) -> Optional[Dict]:
        """Get single provider by ID."""
        row = self.db.fetchone("SELECT * FROM providers WHERE provider_id = ?", (provider_id,))
        return self._row_to_provider(row) if row else None

    def _row_to_provider(self, row: sqlite3.Row) -> Dict:
        return {
            "provider_id": row["provider_id"],
            "name": row["name"],
            "endpoint": row["endpoint"],
            "models": json.loads(row["models"]),
            "auth_configured": bool(row["auth_configured"]),
            "capabilities": json.loads(row["capabilities"]),
            "priority": row["priority"],
            "health": row["health"],
            "rate_limit_status": {
                "remaining": row["rate_limit_remaining"],
                "reset_at": row["rate_limit_reset_at"],
                "limit": row["rate_limit_limit"],
                "window_seconds": row["rate_limit_window_seconds"],
            }
            if row["rate_limit_limit"] is not None
            else None,
            "last_success": row["last_success"],
            "last_failure": row["last_failure"],
            "cooldown_until": row["cooldown_until"],
            "usage_today": row["usage_today"],
        }

    def record_rate_limit_event(
        self,
        provider_id: str,
        model: Optional[str],
        agent_id: str,
        http_status: int,
        retry_after_header: Optional[int],
        reset_header: Optional[str],
        response_body: str,
        is_quota_exhausted: bool,
    ) -> Dict:
        """Record a rate-limit event and update provider cooldown."""
        with self._lock:
            now = datetime.now(timezone.utc).isoformat()

            # Get or create rate-limit detector for this provider
            if provider_id not in self._detectors:
                self._detectors[provider_id] = RateLimitDetector(provider_id)
            detector = self._detectors[provider_id]

            # Build headers dict for detection
            headers = {}
            if retry_after_header:
                headers["Retry-After"] = str(retry_after_header)
            if reset_header:
                headers["X-RateLimit-Reset"] = reset_header

            # Detect and classify using RateLimitDetector
            event = detector.detect(
                http_status=http_status,
                headers=headers,
                response_body=response_body,
                agent_id=agent_id,
                model=model,
            )

            # Override is_quota_exhausted with detector's classification
            is_quota_exhausted = event.is_quota_exhausted
            cooldown_seconds = event.cooldown_seconds
            cooldown_until = event.cooldown_until

            # Record event in database
            self.db.execute(
                """
                INSERT INTO rate_limit_events
                (provider_id, model, agent_id, http_status, retry_after_header,
                 reset_header, response_body, is_quota_exhausted)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    provider_id,
                    model,
                    agent_id,
                    http_status,
                    retry_after_header,
                    reset_header,
                    response_body[:2000],
                    is_quota_exhausted,
                ),
            )

            # Update provider status
            health = "quota_exhausted" if is_quota_exhausted else "rate_limited"
            cooldown_dt = (
                datetime.fromisoformat(cooldown_until.replace("Z", "+00:00"))
                if cooldown_until else None
            )
            cooldown_iso = (
                cooldown_dt.isoformat() if cooldown_dt else None
            )
            self.db.execute(
                """
                UPDATE providers SET
                    health = ?,
                    cooldown_until = ?,
                    last_failure = ?,
                    updated_at = ?
                WHERE provider_id = ?
                """,
                (health, cooldown_iso, now, now, provider_id),
            )

            # Record incident
            self.db.execute(
                """
                INSERT INTO incidents (type, severity, provider_id, agent_id, description, details, recovery_action)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "rate_limit",
                    "critical" if is_quota_exhausted else "warning",
                    provider_id,
                    agent_id,
                    f"Provider {provider_id} returned HTTP {http_status}",
                    json.dumps({
                        "model": model,
                        "http_status": http_status,
                        "retry_after": retry_after_header,
                        "reset_header": reset_header,
                        "is_quota_exhausted": is_quota_exhausted,
                        "cooldown_seconds": cooldown_seconds,
                    }),
                    "cooldown" if not is_quota_exhausted else "await_quota_reset",
                ),
            )

            # Trip circuit breaker
            if provider_id not in self._circuit_breakers:
                self._circuit_breakers[provider_id] = CircuitBreaker(provider_id)
            cb = self._circuit_breakers[provider_id]
            cb.record_failure(http_status)

            return {
                "provider_id": provider_id,
                "status": "cooldown" if not is_quota_exhausted else "quota_exhausted",
                "reason": health,
                "cooldown_until": cooldown_iso,
                "retry_after_seconds": event.cooldown_seconds,
                "model_specific": model is not None,
                "affected_models": [model] if model else [],
                "circuit_breaker_state": cb.state.value,
                "consecutive_failures": cb.consecutive_failures,
            }

    def get_cooldown_status(self, provider_id: str) -> Dict:
        """Get current cooldown status for a provider."""
        row = self.db.fetchone(
            "SELECT * FROM providers WHERE provider_id = ?", (provider_id,)
        )
        if not row:
            return {"provider_id": provider_id, "status": "unknown"}

        # Get circuit breaker status
        cb = self._circuit_breakers.get(provider_id)
        cb_status = cb.get_status() if cb else {
            "state": "closed",
            "consecutive_failures": 0,
            "retry_after_seconds": 0,
        }

        # Get recovery detector info
        recovery = self._recovery_detector.get_last_probe(provider_id)
        recovery_info = None
        if recovery:
            recovery_info = {
                "last_probe": recovery.timestamp,
                "last_probe_success": recovery.success,
                "last_probe_error": recovery.error,
            }

        cooldown_until = row["cooldown_until"]
        if cooldown_until:
            try:
                cooldown_dt = datetime.fromisoformat(cooldown_until.replace("Z", "+00:00"))
                now = datetime.now(timezone.utc)
                retry_after = max(0, int((cooldown_dt - now).total_seconds()))
                if retry_after > 0:
                    return {
                        "provider_id": provider_id,
                        "status": "cooldown",
                        "reason": row["health"],
                        "cooldown_until": cooldown_until,
                        "retry_after_seconds": retry_after,
                        "model_specific": False,
                        "affected_models": json.loads(row["models"]),
                        "circuit_breaker": cb_status,
                        "recovery": recovery_info,
                    }
            except Exception:
                pass

        return {
            "provider_id": provider_id,
            "status": "healthy" if row["health"] != "rate_limited" else row["health"],
            "cooldown_until": None,
            "retry_after_seconds": 0,
            "circuit_breaker": cb_status,
            "recovery": recovery_info,
        }

    def record_success(self, provider_id: str, model: Optional[str] = None):
        """Record successful request to provider."""
        now = datetime.now(timezone.utc).isoformat()
        self.db.execute(
            """
            UPDATE providers SET
                health = 'healthy',
                last_success = ?,
                cooldown_until = NULL,
                updated_at = ?,
                usage_today = usage_today + 1
            WHERE provider_id = ?
            """,
            (now, now, provider_id),
        )
        # Reset circuit breaker and detector on success
        if provider_id in self._circuit_breakers:
            self._circuit_breakers[provider_id].record_success()
        if provider_id in self._detectors:
            self._detectors[provider_id].record_success()

    def _on_provider_recovered(self, provider_id: str):
        """Callback when a provider recovers — re-enable queue processing."""
        now = datetime.now(timezone.utc).isoformat()
        self.db.execute(
            """
            UPDATE providers SET
                health = 'healthy',
                cooldown_until = NULL,
                updated_at = ?
            WHERE provider_id = ?
            """,
            (now, provider_id),
        )
        # Reset circuit breaker
        if provider_id in self._circuit_breakers:
            self._circuit_breakers[provider_id].reset()
        # Record recovery incident
        self.db.execute(
            """
            INSERT INTO incidents (type, severity, provider_id, agent_id, description, details, recovery_action, resolved, resolved_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "provider_recovery",
                "info",
                provider_id,
                "supervisor",
                f"Provider {provider_id} has recovered — resuming normal operations",
                json.dumps({"recovered_at": now}),
                "resume_queue_processing",
                1,
                now,
            ),
        )

    def check_provider_health(self, provider_id: str) -> Dict:
        """Perform active health check on provider."""
        provider = self.get_provider(provider_id)
        if not provider:
            return {"provider_id": provider_id, "health": "unknown", "error": "Not found"}

        # Check circuit breaker — if open, don't probe
        cb = self._circuit_breakers.get(provider_id)
        if cb and cb.state == CircuitState.OPEN:
            return {
                "provider_id": provider_id,
                "health": "circuit_open",
                "circuit_breaker_state": cb.state.value,
                "retry_after_seconds": cb.get_status().get("retry_after_seconds", 0),
                "message": "Circuit breaker is open — provider temporarily blocked",
            }

        # Simple HTTP check (HEAD request to endpoint)
        try:
            req = urllib.request.Request(provider["endpoint"], method="HEAD")
            req.add_header("User-Agent", "LIFELINE-Supervisor/1.0")
            with urllib.request.urlopen(req, timeout=5) as response:
                if response.status < 500:
                    self.record_success(provider_id)
                    cb_status = cb.get_status() if cb else {}
                    return {
                        "provider_id": provider_id,
                        "health": "healthy",
                        "circuit_breaker_state": cb_status.get("state", "closed"),
                    }
        except urllib.error.HTTPError as e:
            headers = dict(e.headers)
            retry_after = e.headers.get("Retry-After")
            reset = e.headers.get("X-RateLimit-Reset") or e.headers.get("Retry-After")
            body = ""
            try:
                body = e.read().decode("utf-8", errors="replace")
            except Exception:
                pass
            if e.code == 429:
                self.record_rate_limit_event(
                    provider_id, None, "supervisor", e.code,
                    int(retry_after) if retry_after and retry_after.isdigit() else None,
                    reset, body, False
                )
                cb_status = cb.get_status() if cb else {}
                return {
                    "provider_id": provider_id,
                    "health": "rate_limited",
                    "circuit_breaker_state": cb_status.get("state", "closed"),
                    "retry_after_seconds": cb_status.get("retry_after_seconds", 0),
                }
            elif e.code == 403:
                self.record_rate_limit_event(
                    provider_id, None, "supervisor", e.code, None, None, body, True
                )
                cb_status = cb.get_status() if cb else {}
                return {
                    "provider_id": provider_id,
                    "health": "quota_exhausted",
                    "circuit_breaker_state": cb_status.get("state", "closed"),
                    "retry_after_seconds": cb_status.get("retry_after_seconds", 0),
                }
            else:
                # Other HTTP error — status < 500 means provider is reachable
                # (e.g. 404 on root path is not an outage).
                if e.code < 500:
                    self.record_success(provider_id)
                    cb_status = cb.get_status() if cb else {}
                    return {
                        "provider_id": provider_id,
                        "health": "healthy",
                        "circuit_breaker_state": cb_status.get("state", "closed"),
                    }
                now = datetime.now(timezone.utc).isoformat()
                self.db.execute(
                    """
                    UPDATE providers SET health = 'unavailable', last_failure = ?, updated_at = ?
                    WHERE provider_id = ?
                    """,
                    (now, now, provider_id),
                )
                return {"provider_id": provider_id, "health": "unavailable", "error": f"HTTP {e.code}"}
        except Exception as e:
            now = datetime.now(timezone.utc).isoformat()
            self.db.execute(
                """
                UPDATE providers SET health = 'unavailable', last_failure = ?, updated_at = ?
                WHERE provider_id = ?
                """,
                (now, now, provider_id),
            )
            return {"provider_id": provider_id, "health": "unavailable", "error": str(e)}

        return {"provider_id": provider_id, "health": "unknown"}


# ─── Task Queue & Protection ──────────────────────────────────────────────────

class TaskQueue:
    """Persistent task queue with checkpointing and recovery."""

    def __init__(self, db: Database):
        self.db = db
        self.safe_recovery = SafeRecoveryManager(db)

    def enqueue_task(
        self,
        agent_id: str,
        project_id: str,
        description: str,
        payload: Dict,
        priority: str = "normal",
        max_retries: int = 3,
        idempotency_key: Optional[str] = None,
    ) -> Optional[Dict]:
        """Add a new task to the queue with idempotency and safety checks."""
        # Idempotency: reject duplicate keys
        if idempotency_key:
            existing = self.safe_recovery.check_idempotency(idempotency_key, str(uuid.uuid4()))
            if existing:
                # Return the existing task instead of creating a duplicate
                existing_task = self.get_task(existing)
                if existing_task:
                    return existing_task

        # Classify task safety
        classification = self.safe_recovery.classify_task(
            str(uuid.uuid4()), description, payload, agent_id
        )

        task_id = idempotency_key or str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()

        try:
            self.db.execute(
                """
                INSERT INTO tasks
                (task_id, agent_id, project_id, description, priority, payload,
                 status, max_retries, created_at, version)
                VALUES (?, ?, ?, ?, ?, ?, 'queued', ?, ?, 1)
                """,
                (
                    task_id,
                    agent_id,
                    project_id,
                    description,
                    priority,
                    json.dumps(payload),
                    max_retries,
                    now,
                ),
            )
        except sqlite3.IntegrityError:
            # Idempotency key collision - return existing
            existing = self.get_task(task_id)
            if existing:
                return existing
            raise

        # Record idempotency key
        if idempotency_key:
            self.safe_recovery.record_idempotency_key(idempotency_key, task_id)

        task = self.get_task(task_id)

        # Attach classification info
        if task:
            task["safety_classification"] = classification.classification.value
            task["safety_reason"] = classification.reason
            task["requires_manual_approval"] = classification.requires_manual_approval

        return task

    def get_task(self, task_id: str) -> Optional[Dict]:
        """Get task by ID."""
        row = self.db.fetchone("SELECT * FROM tasks WHERE task_id = ?", (task_id,))
        return self._row_to_task(row) if row else None

    def list_tasks(
        self,
        agent_id: Optional[str] = None,
        status: Optional[str] = None,
        project_id: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Dict]:
        """List tasks with filters."""
        query = "SELECT * FROM tasks WHERE 1=1"
        params = []

        if agent_id:
            query += " AND agent_id = ?"
            params.append(agent_id)
        if status:
            query += " AND status = ?"
            params.append(status)
        if project_id:
            query += " AND project_id = ?"
            params.append(project_id)

        query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        rows = self.db.fetchall(query, tuple(params))
        return [self._row_to_task(r) for r in rows]

    def update_checkpoint(
        self,
        task_id: str,
        checkpoint: Dict,
        files_modified: List[str],
        pending_actions: List[str],
    ) -> Optional[Dict]:
        """Update task checkpoint (optimistic locking via version)."""
        now = datetime.now(timezone.utc).isoformat()
        result = self.db.execute(
            """
            UPDATE tasks SET 
                checkpoint = ?,
                files_modified = ?,
                pending_actions = ?,
                last_checkpoint_at = ?,
                status = 'checkpointed',
                version = version + 1
            WHERE task_id = ?
            """,
            (
                json.dumps(checkpoint),
                json.dumps(files_modified),
                json.dumps(pending_actions),
                now,
                task_id,
            ),
        )
        if result.rowcount == 0:
            return None
        return self.get_task(task_id)

    def start_task(self, task_id: str) -> Optional[Dict]:
        """Mark task as running."""
        now = datetime.now(timezone.utc).isoformat()
        self.db.execute(
            """
            UPDATE tasks SET status = 'running', started_at = ?, version = version + 1
            WHERE task_id = ? AND status IN ('queued', 'checkpointed')
            """,
            (now, task_id),
        )
        return self.get_task(task_id)

    def complete_task(
        self, task_id: str, output: str, files_modified: List[str], result: str = "success"
    ) -> Optional[Dict]:
        """Mark task as completed."""
        now = datetime.now(timezone.utc).isoformat()
        self.db.execute(
            """
            UPDATE tasks SET 
                status = 'completed',
                completed_at = ?,
                checkpoint = ?,
                files_modified = ?,
                version = version + 1
            WHERE task_id = ?
            """,
            (
                now,
                json.dumps({"output": output, "files": files_modified}),
                json.dumps(files_modified),
                task_id,
            ),
        )
        return self.get_task(task_id)

    def fail_task(
        self,
        task_id: str,
        failure_reason: str,
        recovery_action: str = "queue_for_later",
        preserve_checkpoint: bool = True,
    ) -> Optional[Dict]:
        """Mark task as failed with recovery info."""
        now = datetime.now(timezone.utc).isoformat()
        self.db.execute(
            """
            UPDATE tasks SET 
                status = 'failed',
                failure_reason = ?,
                recovery_status = ?,
                completed_at = ?,
                version = version + 1
            WHERE task_id = ?
            """,
            (failure_reason, recovery_action, now, task_id),
        )
        return self.get_task(task_id)

    def recover_task(
        self,
        task_id: str,
        recovery_mode: str = "resume_from_checkpoint",
        new_agent_id: Optional[str] = None,
        manual_approved: bool = False,
    ) -> Optional[Dict]:
        """Request task recovery with safety checks."""
        task = self.get_task(task_id)
        if not task:
            return None

        if task["status"] not in ("failed", "awaiting_recovery"):
            return task

        # Classify task safety for recovery
        classification = self.safe_recovery.classify_task(
            task_id,
            task["description"],
            task.get("payload", {}),
            task.get("agent_id", "unknown"),
        )

        # If task requires manual approval and not approved, move to awaiting_recovery
        if classification.requires_manual_approval and not manual_approved:
            self.db.execute(
                """
                UPDATE tasks SET
                    status = 'awaiting_recovery',
                    recovery_status = 'pending_approval',
                    version = version + 1
                WHERE task_id = ?
                """,
                (task_id,),
            )
            task = self.get_task(task_id)
            task["safety_classification"] = classification.classification.value
            task["safety_reason"] = classification.reason
            task["requires_manual_approval"] = True
            return task

        # Validate state transition
        if not self.safe_recovery.validate_transition(task["status"], "queued"):
            return task

        now = datetime.now(timezone.utc).isoformat()
        agent_id = new_agent_id or task["agent_id"]

        self.db.execute(
            """
            UPDATE tasks SET
                status = 'queued',
                agent_id = ?,
                recovery_status = 'in_progress',
                retry_count = retry_count + 1,
                version = version + 1
            WHERE task_id = ?
            """,
            (agent_id, task_id),
        )
        task = self.get_task(task_id)
        task["safety_classification"] = classification.classification.value
        task["safety_reason"] = classification.reason
        task["requires_manual_approval"] = False
        return task

    def detect_stale_tasks(
        self, threshold_seconds: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """Detect tasks that appear stale/interrupted (running without checkpoint)."""
        running = self.list_tasks(status="running")
        checkpointed = self.list_tasks(status="checkpointed")
        all_tasks = running + checkpointed

        stale_info = self.safe_recovery.detect_stale_tasks(
            all_tasks, threshold_seconds=threshold_seconds
        )

        result = []
        for info in stale_info:
            task = self.get_task(info.task_id)
            if task:
                task["stale_seconds"] = info.stale_seconds
                task["recovery_required"] = info.recovery_required
                task["interrupted"] = True
                result.append(task)

        return result

    def _row_to_task(self, row: sqlite3.Row) -> Dict:
        return {
            "task_id": row["task_id"],
            "agent_id": row["agent_id"],
            "project_id": row["project_id"],
            "description": row["description"],
            "priority": row["priority"],
            "payload": json.loads(row["payload"]),
            "status": row["status"],
            "checkpoint": json.loads(row["checkpoint"]) if row["checkpoint"] else None,
            "files_modified": json.loads(row["files_modified"]) if row["files_modified"] else [],
            "pending_actions": json.loads(row["pending_actions"]) if row["pending_actions"] else [],
            "failure_reason": row["failure_reason"],
            "recovery_status": row["recovery_status"],
            "created_at": row["created_at"],
            "started_at": row["started_at"],
            "completed_at": row["completed_at"],
            "last_checkpoint_at": row["last_checkpoint_at"],
            "retry_count": row["retry_count"],
            "max_retries": row["max_retries"],
            "version": row["version"],
        }


# ─── Bridge & Process Monitoring ──────────────────────────────────────────────

class ProcessMonitor:
    """Monitors agent bridges and Hermes gateway."""

    def __init__(self):
        self.bridges = BRIDGES

    def check_bridge(self, bridge_id: str) -> Dict:
        """Check single bridge health."""
        bridge = self.bridges[bridge_id]
        start = time.time()
        try:
            req = urllib.request.Request(f"{bridge['url']}/.well-known/agent-card.json")
            with urllib.request.urlopen(req, timeout=3) as response:
                card = json.loads(response.read().decode())
            return {
                "id": bridge_id,
                "name": bridge["name"],
                "port": bridge["port"],
                "status": "reachable",
                "agent_name": card.get("name", bridge["name"]),
                "latency_ms": round((time.time() - start) * 1000),
                "last_check": datetime.now(timezone.utc).isoformat(),
            }
        except Exception as e:
            return {
                "id": bridge_id,
                "name": bridge["name"],
                "port": bridge["port"],
                "status": "offline",
                "error": str(e),
                "latency_ms": None,
                "last_check": datetime.now(timezone.utc).isoformat(),
            }

    def check_all_bridges(self) -> List[Dict]:
        """Check all bridges."""
        return [self.check_bridge(bid) for bid in self.bridges]

    def check_hermes(self) -> Dict:
        """Check Hermes gateway process."""
        start = time.time()
        try:
            result = subprocess.run(
                ["proot-distro", "login", "ubuntu", "--", "bash", "-lc", "pgrep -af '[h]ermes gateway run'"],
                capture_output=True, text=True, timeout=5
            )
            running = result.returncode == 0 and bool(result.stdout.strip())
            return {
                "id": "hermes",
                "name": "Hermes",
                "agent_name": "Hermes · Chief Orchestrator",
                "status": "reachable" if running else "offline",
                "description": "Hermes gateway process detected" if running else "Hermes gateway process not detected",
                "latency_ms": round((time.time() - start) * 1000) if running else None,
                "last_check": datetime.now(timezone.utc).isoformat(),
            }
        except Exception as e:
            return {
                "id": "hermes",
                "name": "Hermes",
                "agent_name": "Hermes · Chief Orchestrator",
                "status": "offline",
                "error": str(e),
                "latency_ms": None,
                "last_check": datetime.now(timezone.utc).isoformat(),
            }


# ─── Supervisor State & Degraded Mode ─────────────────────────────────────────

class SupervisorState:
    """Manages supervisor lifecycle state."""

    def __init__(self, db: Database):
        self.db = db

    def set_running(self, pid: int):
        """Mark supervisor as running."""
        now = datetime.now(timezone.utc).isoformat()
        self.db.execute(
            """
            UPDATE supervisor_state SET 
                status = 'running', pid = ?, started_at = ?, last_heartbeat = ?, degraded_mode = 0
            WHERE id = 1
            """,
            (pid, now, now),
        )

    def set_stopped(self):
        """Mark supervisor as stopped."""
        self.db.execute(
            "UPDATE supervisor_state SET status = 'stopped', pid = NULL, last_heartbeat = NULL WHERE id = 1"
        )

    def heartbeat(self):
        """Update last heartbeat."""
        now = datetime.now(timezone.utc).isoformat()
        self.db.execute(
            "UPDATE supervisor_state SET last_heartbeat = ? WHERE id = 1", (now,)
        )

    def get_state(self) -> Dict:
        """Get current supervisor state."""
        row = self.db.fetchone("SELECT * FROM supervisor_state WHERE id = 1")
        if not row:
            return {"status": "unknown"}
        return {
            "status": row["status"],
            "pid": row["pid"],
            "started_at": row["started_at"],
            "last_heartbeat": row["last_heartbeat"],
            "degraded_mode": bool(row["degraded_mode"]),
            "degraded_reason": row["degraded_reason"],
            "version": row["version"],
        }

    def set_degraded_mode(self, enabled: bool, reason: str = ""):
        """Enable/disable degraded mode."""
        self.db.execute(
            """
            UPDATE supervisor_state SET 
                degraded_mode = ?, degraded_reason = ?
            WHERE id = 1
            """,
            (1 if enabled else 0, reason if enabled else ""),
        )

    def get_uptime_seconds(self) -> int:
        """Get supervisor uptime in seconds."""
        row = self.db.fetchone("SELECT started_at FROM supervisor_state WHERE id = 1")
        if not row or not row["started_at"]:
            return 0
        try:
            started = datetime.fromisoformat(row["started_at"].replace("Z", "+00:00"))
            return int((datetime.now(timezone.utc) - started).total_seconds())
        except Exception:
            return 0


# ─── HTTP API Handler ─────────────────────────────────────────────────────────

class LifelineHandler(BaseHTTPRequestHandler):
    """HTTP handler for LIFELINE supervisor API."""

    def __init__(self, *args, supervisor: "LifelineSupervisor", **kwargs):
        self.supervisor = supervisor
        super().__init__(*args, **kwargs)

    def send_json(self, data: Dict, status: int = 200):
        """Send JSON response."""
        body = json.dumps(data, default=str).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_error_response(self, error_type: str, title: str, status: int, detail: str, instance: str = "", retry_after: Optional[int] = None):
        """Send RFC 7807 error response."""
        error = {
            "type": f"https://arthurcorp.dev/errors/{error_type}",
            "title": title,
            "status": status,
            "detail": detail,
            "instance": instance,
        }
        if retry_after:
            error["retry_after_seconds"] = retry_after
        self.send_json(
            {"success": False, "error": error, "meta": {"request_id": str(uuid.uuid4()), "timestamp": datetime.now(timezone.utc).isoformat()}},
            status,
        )

    def do_GET(self):
        path = self.path.split("?", 1)[0]

        # Health & readiness
        if path == "/health":
            return self.send_json({"status": "healthy", "uptime_seconds": self.supervisor.state.get_uptime_seconds(), "version": VERSION})
        if path == "/ready":
            checks = {
                "sqlite": True,
                "provider_registry": len(self.supervisor.provider_manager.list_providers()) > 0,
                "queue": True,
            }
            return self.send_json({"ready": all(checks.values()), "checks": checks})

        # Supervisor status
        if path == "/v1/status":
            state = self.supervisor.state.get_state()
            bridges = self.supervisor.process_monitor.check_all_bridges()
            hermes = self.supervisor.process_monitor.check_hermes()
            providers = self.supervisor.provider_manager.list_providers()

            provider_summary = {
                "total": len(providers),
                "healthy": sum(1 for p in providers if p["health"] == "healthy"),
                "degraded": sum(1 for p in providers if p["health"] == "degraded"),
                "rate_limited": sum(1 for p in providers if p["health"] == "rate_limited"),
                "unavailable": sum(1 for p in providers if p["health"] == "unavailable"),
            }

            task_counts = self.supervisor.task_queue.db.fetchall(
                "SELECT status, COUNT(*) as cnt FROM tasks GROUP BY status"
            )
            tasks = {row["status"]: row["cnt"] for row in task_counts}

            return self.send_json({
                "supervisor": {
                    **state,
                    "uptime_seconds": self.supervisor.state.get_uptime_seconds(),
                },
                "providers": provider_summary,
                "tasks": {
                    "queued": tasks.get("queued", 0),
                    "running": tasks.get("running", 0),
                    "completed": tasks.get("completed", 0),
                    "failed": tasks.get("failed", 0),
                    "awaiting_recovery": tasks.get("awaiting_recovery", 0),
                },
                "bridges": {b["id"]: {"port": b["port"], "status": b["status"], "last_check": b["last_check"]} for b in bridges},
                "hermes": {"status": hermes["status"], "last_check": hermes["last_check"]},
                "degraded_mode": state["degraded_mode"],
                "last_429_incident": self._get_last_429(),
            })

        # Providers
        if path == "/v1/providers":
            return self.send_json({"providers": self.supervisor.provider_manager.list_providers()})

        if path.startswith("/v1/providers/") and path.endswith("/cooldown"):
            provider_id = path.split("/")[3]
            return self.send_json(self.supervisor.provider_manager.get_cooldown_status(provider_id))

        # Tasks
        if path == "/v1/tasks":
            # Parse query params
            from urllib.parse import parse_qs, urlparse
            parsed = urlparse(self.path)
            params = parse_qs(parsed.query)
            agent_id = params.get("agent_id", [None])[0]
            status = params.get("status", [None])[0]
            project_id = params.get("project_id", [None])[0]
            limit = int(params.get("limit", [50])[0])
            offset = int(params.get("offset", [0])[0])
            return self.send_json({
                "tasks": self.supervisor.task_queue.list_tasks(agent_id, status, project_id, limit, offset)
            })

        if path == "/v1/tasks/stale":
            from urllib.parse import parse_qs, urlparse
            parsed = urlparse(self.path)
            params = parse_qs(parsed.query)
            threshold = int(params.get("threshold", [600])[0])
            stale_tasks = self.supervisor.task_queue.detect_stale_tasks(threshold_seconds=threshold)
            return self.send_json({"stale_tasks": stale_tasks})

        if path.startswith("/v1/tasks/") and path.endswith("/recovery-checklist"):
            task_id = path.split("/")[3]
            task = self.supervisor.task_queue.get_task(task_id)
            if not task:
                return self.send_error_response("TASK_NOT_FOUND", "Task Not Found", 404, f"Task {task_id} not found", path)
            classification = self.supervisor.task_queue.safe_recovery.classify_task(
                task_id,
                task["description"],
                task.get("payload", {}),
                task.get("agent_id", "unknown"),
            )
            stale_info = None
            if task["status"] in ("running", "checkpointed"):
                stale_list = self.supervisor.task_queue.detect_stale_tasks()
                for s in stale_list:
                    if s["task_id"] == task_id:
                        stale_info = s
                        break
            checklist = self.supervisor.task_queue.safe_recovery.get_recovery_checklist(
                task_id, classification, stale_info
            )
            return self.send_json(checklist)

        if path.startswith("/v1/tasks/"):
            task_id = path.split("/")[3]
            task = self.supervisor.task_queue.get_task(task_id)
            if not task:
                return self.send_error_response("TASK_NOT_FOUND", "Task Not Found", 404, f"Task {task_id} not found", path)
            return self.send_json(task)

        # Fallback — Stage 4
        if path == "/v1/fallback/registry":
            return self.send_json(self.supervisor.provider_registry.to_dict())

        if path == "/v1/fallback/providers":
            from urllib.parse import parse_qs, urlparse
            parsed = urlparse(self.path)
            params = parse_qs(parsed.query)
            required_caps = params.get("required_capabilities", [None])[0]
            caps_list = required_caps.split(",") if required_caps else None
            exclude_limited = params.get("exclude_rate_limited", ["true"])[0].lower() == "true"
            providers = self.supervisor.provider_registry.get_available_providers(
                required_capabilities=caps_list,
                exclude_rate_limited=exclude_limited,
            )
            return self.send_json({"providers": providers})

        if path == "/v1/fallback/match":
            from urllib.parse import parse_qs, urlparse
            parsed = urlparse(self.path)
            params = parse_qs(parsed.query)
            provider_id = params.get("provider_id", [None])[0]
            model = params.get("model", [None])[0]
            required_caps = params.get("required_capabilities", ["coding"])[0].split(",")
            if not provider_id or not model:
                return self.send_error_response(
                    "VALIDATION_ERROR", "Validation Error", 400,
                    "provider_id and model are required", path
                )
            match = self.supervisor.capability_matcher.match(
                provider_id, model, required_caps
            )
            return self.send_json({
                "provider_id": match.provider_id,
                "model": match.model,
                "compatibility_score": match.compatibility_score,
                "meets_requirements": match.meets_requirements,
                "missing_capabilities": match.missing_capabilities,
                "is_inferior": match.is_inferior,
            })

        if path == "/v1/fallback/route":
            from urllib.parse import parse_qs, urlparse
            parsed = urlparse(self.path)
            params = parse_qs(parsed.query)
            task_id = params.get("task_id", [None])[0]
            primary_provider = params.get("primary_provider", ["nvidia"])[0]
            primary_model = params.get("primary_model", [None])[0]
            required_caps = params.get("required_capabilities", ["coding"])[0].split(",")
            is_critical = params.get("is_critical", ["false"])[0].lower() == "true"
            is_paid = params.get("is_paid", ["false"])[0].lower() == "true"
            if not task_id or not primary_model:
                return self.send_error_response(
                    "VALIDATION_ERROR", "Validation Error", 400,
                    "task_id and primary_model are required", path
                )
            decision = self.supervisor.fallback_router.route(
                task_id=task_id,
                primary_provider=primary_provider,
                primary_model=primary_model,
                required_capabilities=required_caps,
                is_critical=is_critical,
                is_paid=is_paid,
            )
            self.supervisor.fallback_reporter.record_decision(decision)
            return self.send_json(decision.to_dict())

        if path == "/v1/fallback/decisions":
            from urllib.parse import parse_qs, urlparse
            parsed = urlparse(self.path)
            params = parse_qs(parsed.query)
            limit = int(params.get("limit", [50])[0])
            offset = int(params.get("offset", [0])[0])
            decision_type = params.get("decision_type", [None])[0]
            decisions = self.supervisor.fallback_reporter.get_decisions(
                limit=limit, offset=offset, decision_type=decision_type
            )
            return self.send_json({"decisions": decisions})

        if path == "/v1/fallback/report":
            return self.send_json(self.supervisor.fallback_reporter.get_report())

        if path == "/v1/fallback/cost":
            return self.send_json(self.supervisor.cost_controller.get_usage_summary())

        if path == "/v1/fallback/policy":
            return self.send_json(self.supervisor.cost_controller.get_policy())

        # Degraded mode
        if path == "/v1/degraded-mode":
            state = self.supervisor.state.get_state()
            return self.send_json({
                "enabled": state["degraded_mode"],
                "reason": state["degraded_reason"],
            })

        # Dashboard
        if path == "/v1/dashboard/lifeline":
            return self.send_json(self._get_dashboard_data())

        # Incidents
        if path == "/v1/incidents":
            from urllib.parse import parse_qs, urlparse
            parsed = urlparse(self.path)
            params = parse_qs(parsed.query)
            limit = int(params.get("limit", [50])[0])
            since = params.get("since", [None])[0]
            query = "SELECT * FROM incidents WHERE 1=1"
            params_list = []
            if since:
                query += " AND created_at >= ?"
                params_list.append(since)
            query += " ORDER BY created_at DESC LIMIT ?"
            params_list.append(limit)
            rows = self.supervisor.db.fetchall(query, tuple(params_list))
            return self.send_json({
                "incidents": [
                    {
                        "id": r["id"],
                        "type": r["type"],
                        "severity": r["severity"],
                        "provider_id": r["provider_id"],
                        "agent_id": r["agent_id"],
                        "description": r["description"],
                        "details": json.loads(r["details"]) if r["details"] else None,
                        "recovery_action": r["recovery_action"],
                        "resolved": bool(r["resolved"]),
                        "resolved_at": r["resolved_at"],
                        "created_at": r["created_at"],
                    }
                    for r in rows
                ]
            })

        self.send_error_response("NOT_FOUND", "Not Found", 404, f"Endpoint {path} not found", path)

    def do_POST(self):
        path = self.path.split("?", 1)[0]

        # Read request body
        content_length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(content_length) if content_length > 0 else b"{}"
        try:
            data = json.loads(body.decode())
        except json.JSONDecodeError:
            return self.send_error_response("VALIDATION_ERROR", "Invalid JSON", 400, "Request body must be valid JSON", path)

        # Provider rate-limit event
        if path.startswith("/v1/providers/") and path.endswith("/rate-limit-event"):
            provider_id = path.split("/")[3]
            result = self.supervisor.provider_manager.record_rate_limit_event(
                provider_id,
                data.get("model"),
                data.get("agent_id", "unknown"),
                data.get("http_status", 429),
                data.get("retry_after_header"),
                data.get("reset_header"),
                data.get("response_body", ""),
                data.get("is_quota_exhausted", False),
            )
            return self.send_json({"success": True, "data": result})

        # Provider health check
        if path.startswith("/v1/providers/") and path.endswith("/health-check"):
            provider_id = path.split("/")[3]
            result = self.supervisor.provider_manager.check_provider_health(provider_id)
            return self.send_json({"success": True, "data": result})

        # Tasks
        if path == "/v1/tasks":
            task = self.supervisor.task_queue.enqueue_task(
                agent_id=data.get("agent_id", "opencode"),
                project_id=data.get("project_id", "project-lifeline"),
                description=data.get("description", ""),
                payload=data.get("payload", {}),
                priority=data.get("priority", "normal"),
                max_retries=data.get("max_retries", 3),
                idempotency_key=data.get("idempotency_key"),
            )
            return self.send_json({"success": True, "data": task})

        if path.startswith("/v1/tasks/") and path.endswith("/checkpoint"):
            task_id = path.split("/")[3]
            task = self.supervisor.task_queue.update_checkpoint(
                task_id,
                data.get("checkpoint", {}),
                data.get("files_modified", []),
                data.get("pending_actions", []),
            )
            if not task:
                return self.send_error_response("TASK_NOT_FOUND", "Task Not Found", 404, f"Task {task_id} not found", path)
            return self.send_json({"success": True, "data": task})

        if path.startswith("/v1/tasks/") and path.endswith("/complete"):
            task_id = path.split("/")[3]
            task = self.supervisor.task_queue.complete_task(
                task_id,
                data.get("output", ""),
                data.get("files_modified", []),
                data.get("result", "success"),
            )
            if not task:
                return self.send_error_response("TASK_NOT_FOUND", "Task Not Found", 404, f"Task {task_id} not found", path)
            return self.send_json({"success": True, "data": task})

        if path.startswith("/v1/tasks/") and path.endswith("/fail"):
            task_id = path.split("/")[3]
            task = self.supervisor.task_queue.fail_task(
                task_id,
                data.get("failure_reason", "Unknown"),
                data.get("recovery_action", "queue_for_later"),
                data.get("preserve_checkpoint", True),
            )
            if not task:
                return self.send_error_response("TASK_NOT_FOUND", "Task Not Found", 404, f"Task {task_id} not found", path)
            return self.send_json({"success": True, "data": task})

        if path.startswith("/v1/tasks/") and path.endswith("/recover"):
            task_id = path.split("/")[3]
            task = self.supervisor.task_queue.recover_task(
                task_id,
                data.get("recovery_mode", "resume_from_checkpoint"),
                data.get("new_agent_id"),
                manual_approved=data.get("manual_approved", False),
            )
            if not task:
                return self.send_error_response("TASK_NOT_FOUND", "Task Not Found", 404, f"Task {task_id} not found", path)
            return self.send_json({"success": True, "data": task})

        # Fallback decision (legacy)
        if path == "/v1/fallback/decision":
            self.supervisor.fallback_reporter.record_decision(
                FallbackDecision(
                    task_id=data.get("task_id", ""),
                    primary_provider=data.get("primary_provider", ""),
                    primary_model=data.get("primary_model", ""),
                    decision=data.get("decision", "use_fallback"),
                    fallback_provider=data.get("fallback_provider"),
                    fallback_model=data.get("fallback_model"),
                    compatibility_score=data.get("capability_match_score"),
                    reason=data.get("reason", ""),
                    requires_authorisation=data.get("authorised_by") is not None,
                    inference_available=True,
                )
            )
            return self.send_json({"success": True})

        # Cost control — authorise paid provider/model
        if path == "/v1/fallback/cost/authorise":
            provider_id = data.get("provider_id")
            model = data.get("model")
            authorised_by = data.get("authorised_by", "Arthur")
            if provider_id:
                self.supervisor.cost_controller.authorise_paid_provider(provider_id, authorised_by)
            if model:
                self.supervisor.cost_controller.authorise_paid_model(model, authorised_by)
            return self.send_json({"success": True, "policy": self.supervisor.cost_controller.get_policy()})

        # Cost control — block provider/model
        if path == "/v1/fallback/cost/block":
            provider_id = data.get("provider_id")
            model = data.get("model")
            if provider_id:
                self.supervisor.cost_controller.block_provider(provider_id)
            if model:
                self.supervisor.cost_controller.block_model(model)
            return self.send_json({"success": True, "policy": self.supervisor.cost_controller.get_policy()})

        # Degraded mode control
        if path == "/v1/degraded-mode":
            enabled = data.get("enabled", False)
            reason = data.get("reason", "manual")
            self.supervisor.state.set_degraded_mode(enabled, reason)
            state = self.supervisor.state.get_state()
            return self.send_json({"success": True, "data": {"enabled": state["degraded_mode"], "reason": state["degraded_reason"]}})

        self.send_error_response("NOT_FOUND", "Not Found", 404, f"Endpoint {path} not found", path)

    def do_PATCH(self):
        # Handle PATCH as POST for task updates
        return self.do_POST()

    def _get_last_429(self) -> Optional[str]:
        """Get timestamp of last 429 incident."""
        row = self.supervisor.db.fetchone(
            "SELECT created_at FROM incidents WHERE type = 'rate_limit' ORDER BY created_at DESC LIMIT 1"
        )
        return row["created_at"] if row else None

    def log_message(self, format, *args):
        """Override to use our logger."""
        logger.info("%s - %s", self.address_string(), format % args)

    def _get_dashboard_data(self) -> Dict:
        """Build comprehensive dashboard data for Control Centre integration."""
        sup = self.supervisor
        state = sup.state.get_state()
        providers = sup.provider_manager.list_providers()
        bridges = sup.process_monitor.check_all_bridges()
        hermes = sup.process_monitor.check_hermes()

        # Organisation health
        healthy_providers = [p for p in providers if p["health"] == "healthy"]
        rate_limited_providers = [p for p in providers if p["health"] == "rate_limited"]
        quota_exhausted_providers = [p for p in providers if p["health"] == "quota_exhausted"]
        unavailable_providers = [p for p in providers if p["health"] == "unavailable"]

        overall_status = "healthy"
        if state["degraded_mode"]:
            overall_status = "degraded"
        elif unavailable_providers or quota_exhausted_providers:
            overall_status = "critical"
        elif rate_limited_providers:
            overall_status = "warning"

        # Bridge status summary
        bridge_summary = {}
        for b in bridges:
            bridge_summary[b["id"]] = {
                "name": b["name"],
                "port": b["port"],
                "status": b["status"],
                "latency_ms": b["latency_ms"],
                "last_check": b["last_check"],
            }

        # Provider summary
        provider_summary = {}
        for p in providers:
            provider_summary[p["provider_id"]] = {
                "name": p["name"],
                "endpoint": p["endpoint"],
                "models": p["models"],
                "health": p["health"],
                "auth_configured": p["auth_configured"],
                "rate_limit": p["rate_limit_status"],
                "last_success": p["last_success"],
                "last_failure": p["last_failure"],
                "cooldown_until": p["cooldown_until"],
                "usage_today": p["usage_today"],
            }

        # Task summary
        task_rows = sup.db.fetchall(
            "SELECT status, COUNT(*) as cnt FROM tasks GROUP BY status"
        )
        task_counts = {row["status"]: row["cnt"] for row in task_rows}

        # Recent rate-limit incidents
        recent_incidents = sup.db.fetchall(
            """
            SELECT * FROM incidents 
            WHERE type = 'rate_limit' 
            ORDER BY created_at DESC 
            LIMIT 10
            """
        )
        incidents_list = [
            {
                "id": r["id"],
                "type": r["type"],
                "severity": r["severity"],
                "provider_id": r["provider_id"],
                "agent_id": r["agent_id"],
                "description": r["description"],
                "details": json.loads(r["details"]) if r["details"] else None,
                "recovery_action": r["recovery_action"],
                "resolved": bool(r["resolved"]),
                "created_at": r["created_at"],
            }
            for r in recent_incidents
        ]

        # Recent all incidents
        all_incidents = sup.db.fetchall(
            "SELECT * FROM incidents ORDER BY created_at DESC LIMIT 20"
        )
        recovery_history = [
            {
                "id": r["id"],
                "type": r["type"],
                "severity": r["severity"],
                "provider_id": r["provider_id"],
                "agent_id": r["agent_id"],
                "description": r["description"],
                "recovery_action": r["recovery_action"],
                "resolved": bool(r["resolved"]),
                "created_at": r["created_at"],
            }
            for r in all_incidents
        ]

        # Fallback info - check primary provider health
        fallback_info = None
        nvidia = sup.provider_manager.get_provider("nvidia")
        if nvidia:
            nvidia_cooldown = sup.provider_manager.get_cooldown_status("nvidia")
            fallback_info = {
                "primary_model": nvidia["models"][0] if nvidia["models"] else None,
                "primary_available": nvidia["health"] == "healthy",
                "primary_cooldown_until": nvidia["cooldown_until"],
                "primary_retry_after": nvidia_cooldown.get("retry_after_seconds", 0),
                "alternatives_available": len(
                    [p for p in providers if p["provider_id"] != "nvidia" and p["health"] == "healthy"]
                ),
                "degraded_mode": state["degraded_mode"],
            }

        return {
            "supervisor": {
                "status": state["status"],
                "uptime_seconds": sup.state.get_uptime_seconds(),
                "version": VERSION,
                "pid": state["pid"],
                "last_heartbeat": state["last_heartbeat"],
                "degraded_mode": state["degraded_mode"],
                "degraded_reason": state["degraded_reason"],
            },
            "organisation_health": {
                "overall_status": overall_status,
                "inference_available": len(healthy_providers) > 0,
                "degraded_mode": state["degraded_mode"],
            },
            "providers": provider_summary,
            "bridges": bridge_summary,
            "hermes": {
                "status": hermes["status"],
                "last_check": hermes["last_check"],
            },
            "rate_limit_monitor": {
                "recent_429_incidents": incidents_list,
                "rate_limited_providers": [
                    p["provider_id"] for p in rate_limited_providers
                ],
                "quota_exhausted_providers": [
                    p["provider_id"] for p in quota_exhausted_providers
                ],
            },
            "task_protection": {
                "queued": task_counts.get("queued", 0),
                "running": task_counts.get("running", 0),
                "completed": task_counts.get("completed", 0),
                "failed": task_counts.get("failed", 0),
                "awaiting_recovery": task_counts.get("awaiting_recovery", 0),
            },
            "fallback_system": fallback_info,
            "recovery_history": recovery_history,
        }


# ─── Main Supervisor Class ────────────────────────────────────────────────────

class LifelineSupervisor:
    """Main LIFELINE supervisor daemon."""

    def __init__(self):
        self.db = Database(DB_PATH)
        self.provider_manager = ProviderManager(self.db)
        self.task_queue = TaskQueue(self.db)
        # Stage 4: Fallback routing components
        self.provider_registry = ProviderRegistry()
        self.capability_matcher = CapabilityMatcher()
        self.cost_controller = CostController()
        self.fallback_router = FallbackRouter(
            self.provider_registry,
            self.capability_matcher,
            self.cost_controller,
        )
        self.fallback_reporter = FallbackReporter(self.db)
        self.process_monitor = ProcessMonitor()
        self.state = SupervisorState(self.db)
        self.server: Optional[ThreadingHTTPServer] = None
        self.running = False
        self.monitor_thread: Optional[threading.Thread] = None

    def start(self):
        """Start the supervisor."""
        logger.info("Starting LIFELINE Supervisor v%s on %s:%d", VERSION, HOST, PORT)

        # Write PID file
        with open(PID_FILE, "w") as f:
            f.write(str(os.getpid()))

        # Update state
        self.state.set_running(os.getpid())

        # Reconcile unfinished tasks from previous runs
        self._reconcile_unfinished_tasks()

        # Start HTTP server
        handler = lambda *args, **kwargs: LifelineHandler(*args, supervisor=self, **kwargs)
        self.server = ThreadingHTTPServer((HOST, PORT), handler)

        # Start monitor thread
        self.running = True
        self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()

        logger.info("LIFELINE Supervisor ready - health: http://%s:%d/health", HOST, PORT)
        self.server.serve_forever()

    def stop(self):
        """Stop the supervisor gracefully."""
        logger.info("Stopping LIFELINE Supervisor...")
        self.running = False
        self.state.set_stopped()

        if self.server:
            try:
                self.server.server_close()  # non-blocking, causes serve_forever to return
            except Exception:
                pass

        # Remove PID file
        if PID_FILE.exists():
            PID_FILE.unlink()

        logger.info("LIFELINE Supervisor stopped")

    def _monitor_loop(self):
        """Background monitoring loop."""
        while self.running:
            try:
                self._check_bridges()
                self._check_providers()
                self._check_stale_tasks()
                self._detect_degraded_mode()
                self.state.heartbeat()
            except Exception as e:
                logger.error("Monitor loop error: %s", e)
            time.sleep(30)  # Check every 30 seconds

    def _reconcile_unfinished_tasks(self):
        """Reconcile tasks left in running/checkpointed state from previous runs."""
        unfinished = self.task_queue.list_tasks(status="running")
        unfinished += self.task_queue.list_tasks(status="checkpointed")

        for task in unfinished:
            logger.warning(
                "Reconciling unfinished task %s (agent=%s, status=%s, retry_count=%d)",
                task["task_id"][:8],
                task["agent_id"],
                task["status"],
                task["retry_count"],
            )
            self.task_queue.recover_task(
                task["task_id"],
                recovery_mode="resume_from_checkpoint",
                new_agent_id=None,
            )

        if unfinished:
            self.db.execute(
                """
                INSERT INTO incidents (type, severity, description, details, recovery_action)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    "startup_recovery",
                    "warning",
                    f"Reconciled {len(unfinished)} unfinished task(s) on supervisor restart",
                    json.dumps({"task_ids": [t["task_id"] for t in unfinished]}),
                    "requeue_for_recovery",
                ),
            )
            logger.info("Reconciled %d unfinished tasks", len(unfinished))

    def _check_bridges(self):
        """Check all bridge processes."""
        for bridge_id in BRIDGES:
            result = self.process_monitor.check_bridge(bridge_id)
            if result["status"] == "offline":
                logger.warning("Bridge %s (%s) is offline", bridge_id, result["name"])
                self.db.execute(
                    """
                    INSERT INTO incidents (type, severity, agent_id, description, details, recovery_action)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "bridge_crash",
                        "warning",
                        bridge_id,
                        f"Bridge {bridge_id} is offline",
                        json.dumps(result),
                        "restart_bridge",
                    ),
                )

    def _check_providers(self):
        """Check provider health."""
        for provider in self.provider_manager.list_providers():
            pid = provider["provider_id"]
            endpoint = provider["endpoint"]

            if provider["health"] in ("rate_limited", "quota_exhausted", "circuit_open"):
                # Use recovery detector to check if cooldown expired
                cooldown = self.provider_manager.get_cooldown_status(pid)
                if cooldown["retry_after_seconds"] <= 0:
                    logger.info("Provider %s cooldown expired, probing for recovery", pid)
                    probe = self.provider_manager._recovery_detector.probe_if_ready(
                        pid, endpoint,
                        provider.get("cooldown_until"),
                        provider["health"],
                    )
                    if probe:
                        if probe.success:
                            logger.info("Provider %s recovered via probe", pid)
                            self.provider_manager.record_success(pid)
                        else:
                            logger.info("Provider %s still unhealthy: %s", pid, probe.error)

            # Also check circuit breaker state
            cb = self.provider_manager._circuit_breakers.get(pid)
            if cb and cb.state == CircuitState.OPEN:
                cb_status = cb.get_status()
                if cb_status["retry_after_seconds"] <= 0:
                    logger.info("Circuit breaker for %s entering half-open", pid)
                    # check_provider_health will handle half-open transition
                    self.provider_manager.check_provider_health(pid)

    def _detect_degraded_mode(self):
        """Detect if all providers are unavailable."""
        providers = self.provider_manager.list_providers()
        healthy = [p for p in providers if p["health"] == "healthy"]

        current_state = self.state.get_state()
        if not healthy and not current_state["degraded_mode"]:
            logger.warning("All providers unavailable - entering DEGRADED MODE")
            self.state.set_degraded_mode(True, "all_providers_unavailable")
            self.db.execute(
                """
                INSERT INTO incidents (type, severity, description, details, recovery_action)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    "provider_outage",
                    "critical",
                    "All inference providers unavailable - degraded mode activated",
                    json.dumps({"providers": [p["provider_id"] for p in providers]}),
                    "await_provider_recovery",
                ),
            )
        elif healthy and current_state["degraded_mode"]:
            logger.info("Provider recovery detected - exiting DEGRADED MODE")
            self.state.set_degraded_mode(False, "")

    def _check_stale_tasks(self):
        """Detect stale/interrupted tasks and record incidents."""
        try:
            stale_tasks = self.task_queue.detect_stale_tasks()
            for task in stale_tasks:
                logger.warning(
                    "Stale task detected: %s (agent=%s, status=%s, stale=%ds)",
                    task["task_id"][:8],
                    task["agent_id"],
                    task["status"],
                    task.get("stale_seconds", 0),
                )
                # Record incident for stale task
                self.db.execute(
                    """
                    INSERT INTO incidents (type, severity, agent_id, description, details, recovery_action)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "stale_task",
                        "warning",
                        task["agent_id"],
                        f"Task {task['task_id'][:8]} appears interrupted ({task.get('stale_seconds', 0)}s without checkpoint)",
                        json.dumps({
                            "task_id": task["task_id"],
                            "agent_id": task["agent_id"],
                            "status": task["status"],
                            "stale_seconds": task.get("stale_seconds", 0),
                        }),
                        "await_recovery",
                    ),
                )
        except Exception as e:
            logger.error("Stale task detection error: %s", e)


# ─── Entry Point ──────────────────────────────────────────────────────────────

def main():
    """Main entry point."""
    # Ensure directories exist
    LIFELINE_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    supervisor = LifelineSupervisor()

    # Signal handlers
    def signal_handler(signum, frame):
        logger.info("Received signal %d, shutting down...", signum)
        supervisor.stop()
        sys.exit(0)

    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)

    try:
        supervisor.start()
    except KeyboardInterrupt:
        supervisor.stop()
    except Exception as e:
        logger.exception("Supervisor crashed: %s", e)
        sys.exit(1)


if __name__ == "__main__":
    main()