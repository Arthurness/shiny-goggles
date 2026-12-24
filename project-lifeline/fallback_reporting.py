#!/usr/bin/env python3
"""
fallback_reporting.py — Fallback reporting for LIFELINE Stage 4.

Tracks and reports on fallback routing:
- Primary model, alternative model, compatibility status
- Reason for substitution, outcome
- Records all fallback decisions in the lifeline.db fallback_decisions table
"""

import json
import threading
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fallback_router import FallbackDecision


class FallbackReporter:
    """
    Reports on fallback routing decisions and outcomes.

    Responsibilities:
    - Record fallback decisions in the database
    - Report primary model, alternative model, compatibility status
    - Track reason for substitution and outcome
    - Provide data for Control Centre dashboard
    """

    def __init__(self, db):
        self.db = db
        self._lock = threading.Lock()
        self._ensure_tables()

    def _ensure_tables(self):
        """Ensure fallback_decisions table exists with all required columns."""
        self.db.execute(
            """
            CREATE TABLE IF NOT EXISTS fallback_decisions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id TEXT NOT NULL,
                primary_provider TEXT NOT NULL,
                primary_model TEXT NOT NULL,
                decision TEXT NOT NULL,
                fallback_provider TEXT,
                fallback_model TEXT,
                compatibility_score REAL,
                reason TEXT NOT NULL,
                requires_authorisation BOOLEAN DEFAULT FALSE,
                inference_available BOOLEAN DEFAULT TRUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        # Migration: add missing columns if table exists from older version
        existing_columns = self._get_table_columns("fallback_decisions")
        if "decision" not in existing_columns:
            self.db.execute(
                "ALTER TABLE fallback_decisions ADD COLUMN decision TEXT NOT NULL DEFAULT 'use_fallback'"
            )
        if "primary_model" not in existing_columns:
            self.db.execute(
                "ALTER TABLE fallback_decisions ADD COLUMN primary_model TEXT NOT NULL DEFAULT ''"
            )
        if "compatibility_score" not in existing_columns:
            self.db.execute(
                "ALTER TABLE fallback_decisions ADD COLUMN compatibility_score REAL"
            )
        if "requires_authorisation" not in existing_columns:
            self.db.execute(
                "ALTER TABLE fallback_decisions ADD COLUMN requires_authorisation BOOLEAN DEFAULT FALSE"
            )
        if "inference_available" not in existing_columns:
            self.db.execute(
                "ALTER TABLE fallback_decisions ADD COLUMN inference_available BOOLEAN DEFAULT TRUE"
            )

        self.db.execute(
            "CREATE INDEX IF NOT EXISTS idx_fallback_decisions_task ON fallback_decisions(task_id)"
        )
        self.db.execute(
            "CREATE INDEX IF NOT EXISTS idx_fallback_decisions_time ON fallback_decisions(created_at)"
        )

    def _get_table_columns(self, table_name: str) -> List[str]:
        """Get column names for a table."""
        rows = self.db.fetchall(f"PRAGMA table_info({table_name})")
        return [row["name"] for row in rows]

    def record_decision(self, decision: FallbackDecision):
        """Record a fallback decision in the database."""
        with self._lock:
            self.db.execute(
                """
                INSERT INTO fallback_decisions
                (task_id, primary_provider, primary_model, decision,
                 fallback_provider, fallback_model, compatibility_score,
                 reason, requires_authorisation, inference_available, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    decision.task_id,
                    decision.primary_provider,
                    decision.primary_model,
                    decision.decision,
                    decision.fallback_provider or "",
                    decision.fallback_model or "",
                    decision.compatibility_score,
                    decision.reason,
                    1 if decision.requires_authorisation else 0,
                    1 if decision.inference_available else 0,
                    decision.timestamp,
                ),
            )

    def get_decisions(
        self,
        limit: int = 50,
        offset: int = 0,
        decision_type: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Get fallback decisions with optional filtering."""
        query = "SELECT * FROM fallback_decisions WHERE 1=1"
        params = []

        if decision_type:
            query += " AND decision = ?"
            params.append(decision_type)

        query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        rows = self.db.fetchall(query, tuple(params))
        return [self._row_to_dict(r) for r in rows]

    def get_decision_summary(self) -> Dict[str, Any]:
        """Get summary of fallback decisions."""
        rows = self.db.fetchall(
            """
            SELECT decision, COUNT(*) as cnt
            FROM fallback_decisions
            GROUP BY decision
            """
        )
        summary = {
            "total": 0,
            "by_decision": {},
        }
        for row in rows:
            summary["by_decision"][row["decision"]] = row["cnt"]
            summary["total"] += row["cnt"]
        return summary

    def get_fallback_outcomes(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Get fallback outcomes for dashboard display."""
        rows = self.db.fetchall(
            """
            SELECT * FROM fallback_decisions
            WHERE decision = 'use_fallback'
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (limit,),
        )
        return [self._row_to_dict(r) for r in rows]

    def get_queue_for_later(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Get tasks queued for later due to no fallback available."""
        rows = self.db.fetchall(
            """
            SELECT * FROM fallback_decisions
            WHERE decision = 'queue_for_later'
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (limit,),
        )
        return [self._row_to_dict(r) for r in rows]

    def get_require_authorisation(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Get tasks requiring authorisation for paid fallback."""
        rows = self.db.fetchall(
            """
            SELECT * FROM fallback_decisions
            WHERE decision = 'require_authorisation'
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (limit,),
        )
        return [self._row_to_dict(r) for r in rows]

    def _row_to_dict(self, row) -> Dict[str, Any]:
        return {
            "id": row["id"],
            "task_id": row["task_id"],
            "primary_provider": row["primary_provider"],
            "primary_model": row["primary_model"],
            "decision": row["decision"],
            "fallback_provider": row["fallback_provider"] or None,
            "fallback_model": row["fallback_model"] or None,
            "compatibility_score": row["compatibility_score"],
            "reason": row["reason"],
            "requires_authorisation": bool(row["requires_authorisation"]),
            "inference_available": bool(row["inference_available"]),
            "created_at": row["created_at"],
        }

    def get_report(self) -> Dict[str, Any]:
        """Get comprehensive fallback report for Control Centre."""
        summary = self.get_decision_summary()
        recent = self.get_decisions(limit=20)
        fallbacks = self.get_fallback_outcomes(limit=10)
        queued = self.get_queue_for_later(limit=10)
        auth_required = self.get_require_authorisation(limit=10)

        return {
            "summary": summary,
            "recent_decisions": recent,
            "fallback_outcomes": fallbacks,
            "queued_for_later": queued,
            "requires_authorisation": auth_required,
            "has_alternatives": self._count_available_fallbacks() > 0,
        }

    def _count_available_fallbacks(self) -> int:
        """Count distinct fallback providers available."""
        rows = self.db.fetchall(
            """
            SELECT COUNT(DISTINCT fallback_provider) as cnt
            FROM fallback_decisions
            WHERE fallback_provider IS NOT NULL
            """
        )
        return rows[0]["cnt"] if rows else 0