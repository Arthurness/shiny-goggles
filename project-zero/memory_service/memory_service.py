#!/usr/bin/env python3
"""
PROJECT ZERO - Central Memory Service
ARTHURCORP Memory Service Daemon (Stage 1)

- Python asyncio single-writer event loop for all DB operations
- SQLite WAL mode
- REST API per API_CONTRACT.md
- Port: 4105 (default)
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import signal
import sqlite3
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse

SERVICE_NAME = "memory-service"
SERVICE_VERSION = "1.0.0"
DEFAULT_PORT = 4105
DEFAULT_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "memory.db")
DEFAULT_PID_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "memory_service.pid")
SCHEMA_VERSION = "1.0"
ORG_ID_DEFAULT = "arthurcorp"

# Global runtime state (set in main)
DB_PATH = DEFAULT_DB_PATH
START_TIME = time.time()
LOOP: Optional[asyncio.AbstractEventLoop] = None
DB_CONN: Optional[sqlite3.Connection] = None
DB_LOCK: Optional[asyncio.Lock] = None
SHUTDOWN_EVENT: Optional[threading.Event] = None


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def new_id(prefix: str = "") -> str:
    u = str(uuid.uuid4())
    return f"{prefix}{u}" if prefix else u


def json_dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def yaml_scalar(value: Any) -> str:
    """Minimal YAML scalar quoting for front-matter fields."""
    s = str(value)
    if s == "":
        return '""'
    if any(ch in s for ch in (":", "#", "\n", "\r", '"', "'", "[", "]", "{", "}")):
        return json.dumps(s, ensure_ascii=False)
    if s.lower() in ("true", "false", "null", "yes", "no"):
        return json.dumps(s, ensure_ascii=False)
    return s


def render_markdown_with_front_matter(record: Dict[str, Any], updated_by: str) -> str:
    """Render a memory record as a Markdown file with ARTHURCORP front-matter."""
    fm = [
        "---",
        f"schema_version: {yaml_scalar(record.get('schema_version', SCHEMA_VERSION))}",
        f"version: {yaml_scalar(record.get('version', 1))}",
        f"updated_by: {yaml_scalar(updated_by)}",
        f"timestamp: {yaml_scalar(record.get('updated_at') or utc_now())}",
        f"record_id: {yaml_scalar(record.get('record_id', ''))}",
        f"record_type: {yaml_scalar(record.get('record_type', ''))}",
        f"org_id: {yaml_scalar(record.get('org_id', ORG_ID_DEFAULT))}",
        f"project_id: {yaml_scalar(record.get('project_id') or '')}",
        f"agent_id: {yaml_scalar(record.get('agent_id') or '')}",
        f"title: {yaml_scalar(record.get('title', ''))}",
        f"status: {yaml_scalar(record.get('status', ''))}",
        f"approval_status: {yaml_scalar(record.get('approval_status', ''))}",
        f"confidence: {yaml_scalar(record.get('confidence', ''))}",
        f"tags: {json.dumps(record.get('tags') or [], ensure_ascii=False)}",
        "---",
        "",
        f"# {record.get('title', '')}",
        "",
        str(record.get("content", "")),
        "",
    ]
    return "\n".join(fm)


def parse_markdown_with_front_matter(text: str) -> Tuple[Dict[str, Any], str]:
    """Parse simple YAML front-matter and Markdown body (Stage 1 subset)."""
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---\n", 4)
    if end == -1:
        return {}, text
    fm_text = text[4:end]
    body = text[end + 5:]
    meta: Dict[str, Any] = {}
    for line in fm_text.splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k = k.strip()
        v = v.strip()
        if not k:
            continue
        try:
            meta[k] = json.loads(v)
        except Exception:
            if len(v) >= 2 and v[0] == v[-1] and v[0] in ("'", '"'):
                meta[k] = v[1:-1]
            elif v.lower() in ("null", "none"):
                meta[k] = None
            elif v.lower() in ("true", "false"):
                meta[k] = v.lower() == "true"
            elif v.isdigit():
                meta[k] = int(v)
            else:
                meta[k] = v
    return meta, body.strip()


def ensure_parent_dir(path: str) -> None:
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)


def parse_json_body(raw: bytes) -> Dict[str, Any]:
    if not raw:
        return {}
    try:
        data = json.loads(raw.decode("utf-8"))
    except Exception as e:
        raise ValueError(f"Invalid JSON body: {e}")
    if not isinstance(data, dict):
        raise ValueError("JSON body must be an object")
    return data


def error_payload(code: str, message: str, details: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    payload: Dict[str, Any] = {"error": code, "message": message}
    if details is not None:
        payload["details"] = details
    return payload


class APIError(Exception):
    def __init__(self, status: int, code: str, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details = details


def get_db() -> sqlite3.Connection:
    assert DB_CONN is not None
    return DB_CONN


def row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
    return {k: row[k] for k in row.keys()}


def normalize_tags(tags: Any) -> List[str]:
    if tags is None:
        return []
    if isinstance(tags, list):
        return [str(t) for t in tags]
    if isinstance(tags, str):
        # allow comma-separated
        return [t.strip() for t in tags.split(",") if t.strip()]
    raise APIError(400, "VALIDATION_ERROR", "tags must be a list of strings")


def record_from_row(row: sqlite3.Row) -> Dict[str, Any]:
    d = row_to_dict(row)
    # decode tags JSON
    tags = d.get("tags")
    if isinstance(tags, str) and tags:
        try:
            d["tags"] = json.loads(tags)
        except Exception:
            d["tags"] = []
    elif tags is None:
        d["tags"] = []
    return d


def init_db(conn: sqlite3.Connection) -> None:
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.execute("PRAGMA busy_timeout=5000;")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS memory_records (
            record_id TEXT PRIMARY KEY,
            record_type TEXT NOT NULL,
            schema_version TEXT NOT NULL DEFAULT '1.0',
            org_id TEXT NOT NULL DEFAULT 'arthurcorp',
            project_id TEXT,
            agent_id TEXT,
            context_id TEXT,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            version INTEGER NOT NULL DEFAULT 1,
            prev_version TEXT,
            created_by TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            approval_status TEXT NOT NULL DEFAULT 'pending',
            approved_by TEXT,
            approved_at TEXT,
            tags TEXT,
            source TEXT NOT NULL,
            confidence TEXT NOT NULL DEFAULT 'confirmed'
        );

        CREATE TABLE IF NOT EXISTS sessions (
            context_id TEXT PRIMARY KEY,
            agent_id TEXT NOT NULL,
            project_id TEXT,
            title TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active'
        );

        CREATE TABLE IF NOT EXISTS events (
            event_id TEXT PRIMARY KEY,
            context_id TEXT,
            event_type TEXT NOT NULL,
            agent_id TEXT,
            project_id TEXT,
            description TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            record_id TEXT
        );

        CREATE TABLE IF NOT EXISTS versions (
            version_id TEXT PRIMARY KEY,
            record_id TEXT NOT NULL,
            version INTEGER NOT NULL,
            content_hash TEXT NOT NULL,
            created_by TEXT NOT NULL,
            created_at TEXT NOT NULL,
            change_summary TEXT,
            FOREIGN KEY(record_id) REFERENCES memory_records(record_id)
        );

        CREATE TABLE IF NOT EXISTS approvals (
            approval_id TEXT PRIMARY KEY,
            record_id TEXT NOT NULL,
            approval_status TEXT NOT NULL,
            approved_by TEXT,
            approved_at TEXT,
            notes TEXT,
            FOREIGN KEY(record_id) REFERENCES memory_records(record_id)
        );

        CREATE TABLE IF NOT EXISTS audit_history (
            audit_id TEXT PRIMARY KEY,
            record_id TEXT NOT NULL,
            action TEXT NOT NULL,
            performed_by TEXT NOT NULL,
            performed_at TEXT NOT NULL,
            details TEXT,
            FOREIGN KEY(record_id) REFERENCES memory_records(record_id)
        );

        CREATE INDEX IF NOT EXISTS idx_records_project ON memory_records(project_id);
        CREATE INDEX IF NOT EXISTS idx_records_agent ON memory_records(agent_id);
        CREATE INDEX IF NOT EXISTS idx_records_type ON memory_records(record_type);
        CREATE INDEX IF NOT EXISTS idx_records_status ON memory_records(status);
        CREATE INDEX IF NOT EXISTS idx_records_approval ON memory_records(approval_status);
        CREATE INDEX IF NOT EXISTS idx_events_context ON events(context_id);
        CREATE INDEX IF NOT EXISTS idx_versions_record ON versions(record_id);
        """
    )
    # FTS5 for search (best-effort; fallback to LIKE if unavailable)
    try:
        conn.execute(
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS memory_records_fts
            USING fts5(record_id, title, content, tags, content='memory_records', content_rowid='rowid')
            """
        )
        # Triggers to keep FTS in sync
        conn.executescript(
            """
            CREATE TRIGGER IF NOT EXISTS memory_records_ai AFTER INSERT ON memory_records BEGIN
                INSERT INTO memory_records_fts(rowid, record_id, title, content, tags)
                VALUES (new.rowid, new.record_id, new.title, new.content, COALESCE(new.tags, ''));
            END;
            CREATE TRIGGER IF NOT EXISTS memory_records_ad AFTER DELETE ON memory_records BEGIN
                INSERT INTO memory_records_fts(memory_records_fts, rowid, record_id, title, content, tags)
                VALUES('delete', old.rowid, old.record_id, old.title, old.content, COALESCE(old.tags, ''));
            END;
            CREATE TRIGGER IF NOT EXISTS memory_records_au AFTER UPDATE ON memory_records BEGIN
                INSERT INTO memory_records_fts(memory_records_fts, rowid, record_id, title, content, tags)
                VALUES('delete', old.rowid, old.record_id, old.title, old.content, COALESCE(old.tags, ''));
                INSERT INTO memory_records_fts(rowid, record_id, title, content, tags)
                VALUES (new.rowid, new.record_id, new.title, new.content, COALESCE(new.tags, ''));
            END;
            """
        )
        # Backfill FTS if empty but records exist
        cur = conn.execute("SELECT COUNT(*) AS c FROM memory_records")
        rec_count = cur.fetchone()[0]
        cur = conn.execute("SELECT COUNT(*) AS c FROM memory_records_fts")
        fts_count = cur.fetchone()[0]
        if rec_count > 0 and fts_count == 0:
            conn.execute(
                "INSERT INTO memory_records_fts(rowid, record_id, title, content, tags) "
                "SELECT rowid, record_id, title, content, COALESCE(tags,'') FROM memory_records"
            )
    except sqlite3.OperationalError:
        # FTS5 not available; search will fall back to LIKE
        pass
    conn.commit()

# ---------------------------
# DB operation helpers (run on asyncio loop thread only)
# ---------------------------

def db_execute(query: str, params: Tuple[Any, ...] = ()) -> sqlite3.Cursor:
    return get_db().execute(query, params)


def db_fetchone(query: str, params: Tuple[Any, ...] = ()) -> Optional[sqlite3.Row]:
    cur = db_execute(query, params)
    return cur.fetchone()


def db_fetchall(query: str, params: Tuple[Any, ...] = ()) -> List[sqlite3.Row]:
    cur = db_execute(query, params)
    return cur.fetchall()


def log_audit(record_id: str, action: str, performed_by: str, details: Optional[Dict[str, Any]] = None) -> None:
    db_execute(
        """
        INSERT INTO audit_history (audit_id, record_id, action, performed_by, performed_at, details)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            new_id("audit_"),
            record_id,
            action,
            performed_by,
            utc_now(),
            json_dumps(details or {}),
        ),
    )


def ensure_record_exists(record_id: str) -> sqlite3.Row:
    row = db_fetchone("SELECT * FROM memory_records WHERE record_id = ?", (record_id,))
    if not row:
        raise APIError(404, "RECORD_NOT_FOUND", f"Record not found: {record_id}")
    return row


def compute_record_hash(title: str, content: str, tags: List[str]) -> str:
    payload = json_dumps({"title": title, "content": content, "tags": tags}, )
    # json_dumps above uses compact separators; keep consistent
    return sha256_hex(payload)


def create_record_op(payload: Dict[str, Any]) -> Dict[str, Any]:
    record_type = str(payload.get("record_type") or "").strip()
    title = str(payload.get("title") or "").strip()
    content = str(payload.get("content") or "")
    created_by = str(payload.get("created_by") or payload.get("agent_id") or "unknown").strip() or "unknown"
    source = str(payload.get("source") or "agent_discovery").strip() or "agent_discovery"
    confidence = str(payload.get("confidence") or "confirmed").strip() or "confirmed"

    if not record_type:
        raise APIError(400, "VALIDATION_ERROR", "record_type is required")
    if not title:
        raise APIError(400, "VALIDATION_ERROR", "title is required")
    if "content" not in payload:
        raise APIError(400, "VALIDATION_ERROR", "content is required")

    tags = normalize_tags(payload.get("tags"))
    record_id = str(payload.get("record_id") or new_id("rec_"))
    now = utc_now()
    version = 1
    status = str(payload.get("status") or "pending_approval")
    approval_status = str(payload.get("approval_status") or "pending")
    approved_by = payload.get("approved_by")
    approved_at = payload.get("approved_at")
    if status == "active" and approval_status == "approved":
        pass
    # default for routine auto-capture could be pending_approval/pending as per contract example
    content_hash = compute_record_hash(title, content, tags)

    conn = get_db()
    try:
        conn.execute("BEGIN")
        conn.execute(
            """
            INSERT INTO memory_records (
                record_id, record_type, schema_version, org_id, project_id, agent_id, context_id,
                title, content, content_hash, version, prev_version, created_by, created_at, updated_at,
                status, approval_status, approved_by, approved_at, tags, source, confidence
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record_id,
                record_type,
                str(payload.get("schema_version") or SCHEMA_VERSION),
                str(payload.get("org_id") or ORG_ID_DEFAULT),
                payload.get("project_id"),
                payload.get("agent_id"),
                payload.get("context_id"),
                title,
                content,
                content_hash,
                version,
                payload.get("prev_version"),
                created_by,
                now,
                now,
                status,
                approval_status,
                approved_by,
                approved_at,
                json_dumps(tags),
                source,
                confidence,
            ),
        )
        conn.execute(
            """
            INSERT INTO versions (version_id, record_id, version, content_hash, created_by, created_at, change_summary)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (new_id("ver_"), record_id, version, content_hash, created_by, now, "initial create"),
        )
        if approval_status in ("approved", "rejected", "pending"):
            conn.execute(
                """
                INSERT INTO approvals (approval_id, record_id, approval_status, approved_by, approved_at, notes)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    new_id("apr_"),
                    record_id,
                    approval_status,
                    approved_by,
                    approved_at,
                    "auto-created on record creation",
                ),
            )
        # Optional event
        if payload.get("context_id") or payload.get("event_type"):
            conn.execute(
                """
                INSERT INTO events (event_id, context_id, event_type, agent_id, project_id, description, timestamp, record_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    new_id("evt_"),
                    payload.get("context_id"),
                    str(payload.get("event_type") or "memory_record_created"),
                    payload.get("agent_id"),
                    payload.get("project_id"),
                    str(payload.get("event_description") or f"Memory record created: {title}"),
                    now,
                    record_id,
                ),
            )
        log_audit(record_id, "create", created_by, {"record_type": record_type, "version": version})
        conn.commit()
    except sqlite3.IntegrityError as e:
        conn.rollback()
        raise APIError(409, "VALIDATION_ERROR", f"Record already exists or constraint failed: {e}")
    except Exception:
        conn.rollback()
        raise

    row = db_fetchone("SELECT * FROM memory_records WHERE record_id = ?", (record_id,))
    assert row is not None
    rec = record_from_row(row)
    # Contract example includes these fields; include a helpful message too.
    rec["message"] = "Record created. Pending Hermes approval." if rec.get("approval_status") == "pending" else "Record created."
    return rec

def get_record_op(record_id: str) -> Dict[str, Any]:
    row = ensure_record_exists(record_id)
    return record_from_row(row)


def list_records_op(filters: Dict[str, Any]) -> Dict[str, Any]:
    where = []
    params: List[Any] = []
    mapping = {
        "org_id": "org_id",
        "project_id": "project_id",
        "agent_id": "agent_id",
        "record_type": "record_type",
        "status": "status",
        "approval_status": "approval_status",
        "context_id": "context_id",
        "confidence": "confidence",
    }
    for k, col in mapping.items():
        v = filters.get(k)
        if v is not None and v != "":
            where.append(f"{col} = ?")
            params.append(v)
    tag = filters.get("tag")
    if tag:
        # tags stored as JSON array string; simple LIKE match is sufficient for Stage 1
        where.append("tags LIKE ?")
        params.append(f'%"{tag}"%')

    # Pagination
    try:
        page = int(filters.get("page", 1))
        page_size = int(filters.get("page_size", 50))
    except Exception:
        raise APIError(400, "VALIDATION_ERROR", "page and page_size must be integers")
    if page < 1:
        page = 1
    if page_size < 1:
        page_size = 1
    if page_size > 200:
        page_size = 200
    offset = (page - 1) * page_size

    where_sql = f"WHERE {' AND '.join(where)}" if where else ""
    total_row = db_fetchone(f"SELECT COUNT(*) AS c FROM memory_records {where_sql}", tuple(params))
    total = int(total_row["c"]) if total_row else 0
    rows = db_fetchall(
        f"SELECT * FROM memory_records {where_sql} ORDER BY updated_at DESC LIMIT ? OFFSET ?",
        tuple(params + [page_size, offset]),
    )
    return {
        "records": [record_from_row(r) for r in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


def search_records_op(q: str, project_id: Optional[str], limit: int) -> Dict[str, Any]:
    q = (q or "").strip()
    if not q:
        raise APIError(400, "VALIDATION_ERROR", "q query parameter is required")
    if limit < 1:
        limit = 1
    if limit > 100:
        limit = 100

    results: List[Dict[str, Any]] = []
    conn = get_db()
    # Try FTS first
    try:
        if project_id:
            sql = (
                "SELECT m.*, bm25(memory_records_fts) AS rank "
                "FROM memory_records_fts f JOIN memory_records m ON m.record_id = f.record_id "
                "WHERE memory_records_fts MATCH ? AND m.project_id = ? "
                "ORDER BY rank LIMIT ?"
            )
            rows = db_fetchall(sql, (q, project_id, limit))
        else:
            sql = (
                "SELECT m.*, bm25(memory_records_fts) AS rank "
                "FROM memory_records_fts f JOIN memory_records m ON m.record_id = f.record_id "
                "WHERE memory_records_fts MATCH ? "
                "ORDER BY rank LIMIT ?"
            )
            rows = db_fetchall(sql, (q, limit))
        for r in rows:
            rec = record_from_row(r)
            content = rec.get("content", "")
            snippet = content[:200] + ("..." if len(content) > 200 else "")
            # bm25: lower is better; convert to a rough score
            rank = r["rank"] if "rank" in r.keys() else 0.0
            score = 1.0 / (1.0 + float(rank)) if rank is not None else 0.5
            results.append({
                "record_id": rec["record_id"],
                "title": rec["title"],
                "snippet": snippet,
                "relevance_score": round(score, 4),
                "project_id": rec.get("project_id"),
                "agent_id": rec.get("agent_id"),
                "record_type": rec.get("record_type"),
            })
        return {"results": results, "query": q, "total": len(results)}
    except sqlite3.OperationalError:
        # FTS not available or query syntax issue; fall back to LIKE
        like = f"%{q}%"
        params: List[Any] = [like, like, like]
        where = "(title LIKE ? OR content LIKE ? OR tags LIKE ?)"
        if project_id:
            where += " AND project_id = ?"
            params.append(project_id)
        rows = db_fetchall(
            f"SELECT * FROM memory_records WHERE {where} ORDER BY updated_at DESC LIMIT ?",
            tuple(params + [limit]),
        )
        for r in rows:
            rec = record_from_row(r)
            content = rec.get("content", "")
            snippet = content[:200] + ("..." if len(content) > 200 else "")
            results.append({
                "record_id": rec["record_id"],
                "title": rec["title"],
                "snippet": snippet,
                "relevance_score": 0.5,
                "project_id": rec.get("project_id"),
                "agent_id": rec.get("agent_id"),
                "record_type": rec.get("record_type"),
            })
        return {"results": results, "query": q, "total": len(results)}

def update_record_op(record_id: str, payload: Dict[str, Any], if_match_version: Optional[int]) -> Dict[str, Any]:
    if if_match_version is None:
        raise APIError(400, "VALIDATION_ERROR", "If-Match header (current version) is required for updates")
    try:
        expected_version = int(if_match_version)
    except Exception:
        raise APIError(400, "VALIDATION_ERROR", "If-Match header must be an integer version")

    conn = get_db()
    try:
        conn.execute("BEGIN")
        row = db_fetchone("SELECT * FROM memory_records WHERE record_id = ?", (record_id,))
        if not row:
            conn.rollback()
            raise APIError(404, "RECORD_NOT_FOUND", f"Record not found: {record_id}")
        current = record_from_row(row)
        current_version = int(current["version"])
        if current_version != expected_version:
            # Log conflict as an event/audit entry for visibility
            conn.execute(
                """
                INSERT INTO events (event_id, context_id, event_type, agent_id, project_id, description, timestamp, record_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    new_id("evt_"),
                    current.get("context_id"),
                    "version_conflict",
                    payload.get("updated_by") or payload.get("agent_id"),
                    current.get("project_id"),
                    f"Version conflict on {record_id}: expected {expected_version}, current {current_version}",
                    utc_now(),
                    record_id,
                ),
            )
            log_audit(record_id, "conflict", str(payload.get("updated_by") or "unknown"), {
                "expected_version": expected_version,
                "current_version": current_version,
            })
            conn.commit()  # commit conflict log
            raise APIError(409, "VERSION_CONFLICT", "Version mismatch: record was modified by another writer", {
                "record_id": record_id,
                "expected_version": expected_version,
                "current_version": current_version,
            })

        # Apply updates
        new_title = str(payload.get("title", current["title"]))
        new_content = str(payload.get("content", current["content"]))
        if "tags" in payload:
            new_tags = normalize_tags(payload.get("tags"))
        else:
            new_tags = current.get("tags") or []
        updated_by = str(payload.get("updated_by") or payload.get("agent_id") or current.get("created_by") or "unknown")
        new_status = str(payload.get("status", current.get("status") or "active"))
        new_approval_status = str(payload.get("approval_status", current.get("approval_status") or "pending"))
        new_approved_by = payload.get("approved_by", current.get("approved_by"))
        new_approved_at = payload.get("approved_at", current.get("approved_at"))
        new_confidence = str(payload.get("confidence", current.get("confidence") or "confirmed"))
        new_source = str(payload.get("source", current.get("source") or "agent_discovery"))
        now = utc_now()
        new_version = current_version + 1
        content_hash = compute_record_hash(new_title, new_content, new_tags)

        conn.execute(
            """
            UPDATE memory_records SET
                title = ?,
                content = ?,
                content_hash = ?,
                version = ?,
                prev_version = ?,
                updated_at = ?,
                status = ?,
                approval_status = ?,
                approved_by = ?,
                approved_at = ?,
                tags = ?,
                source = ?,
                confidence = ?,
                project_id = COALESCE(?, project_id),
                agent_id = COALESCE(?, agent_id),
                context_id = COALESCE(?, context_id)
            WHERE record_id = ? AND version = ?
            """,
            (
                new_title,
                new_content,
                content_hash,
                new_version,
                current.get("record_id") if current_version == 1 else current.get("prev_version"),
                now,
                new_status,
                new_approval_status,
                new_approved_by,
                new_approved_at,
                json_dumps(new_tags),
                new_source,
                new_confidence,
                payload.get("project_id"),
                payload.get("agent_id"),
                payload.get("context_id"),
                record_id,
                expected_version,
            ),
        )
        # Verify update happened (race guard, though single-writer should prevent)
        changes = conn.execute("SELECT changes() AS c").fetchone()["c"]
        if changes == 0:
            conn.rollback()
            # re-read to report conflict
            latest = db_fetchone("SELECT version FROM memory_records WHERE record_id = ?", (record_id,))
            latest_ver = int(latest["version"]) if latest else -1
            raise APIError(409, "VERSION_CONFLICT", "Version mismatch during update", {
                "record_id": record_id,
                "expected_version": expected_version,
                "current_version": latest_ver,
            })

        conn.execute(
            """
            INSERT INTO versions (version_id, record_id, version, content_hash, created_by, created_at, change_summary)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                new_id("ver_"),
                record_id,
                new_version,
                content_hash,
                updated_by,
                now,
                str(payload.get("change_summary") or "update"),
            ),
        )
        log_audit(record_id, "update", updated_by, {
            "from_version": expected_version,
            "to_version": new_version,
        })
        conn.commit()
    except APIError:
        # ensure rollback for non-committed paths
        try:
            conn.rollback()
        except Exception:
            pass
        raise
    except Exception:
        conn.rollback()
        raise

    row = db_fetchone("SELECT * FROM memory_records WHERE record_id = ?", (record_id,))
    assert row is not None
    return record_from_row(row)


def list_versions_op(record_id: str) -> Dict[str, Any]:
    ensure_record_exists(record_id)
    rows = db_fetchall(
        "SELECT * FROM versions WHERE record_id = ? ORDER BY version DESC",
        (record_id,),
    )
    return {
        "record_id": record_id,
        "versions": [row_to_dict(r) for r in rows],
        "total": len(rows),
    }


def get_conflicts_op() -> Dict[str, Any]:
    # We log conflicts as events (event_type='version_conflict')
    rows = db_fetchall(
        """
        SELECT e.*, m.title AS record_title, m.version AS current_version, m.updated_at AS record_updated_at
        FROM events e
        LEFT JOIN memory_records m ON m.record_id = e.record_id
        WHERE e.event_type = 'version_conflict'
        ORDER BY e.timestamp DESC
        LIMIT 200
        """
    )
    items = []
    for r in rows:
        d = row_to_dict(r)
        items.append(d)
    return {"conflicts": items, "total": len(items)}


def approval_op(record_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    approval_status = str(payload.get("approval_status") or "").strip().lower()
    if approval_status not in ("approved", "rejected", "pending"):
        raise APIError(400, "VALIDATION_ERROR", "approval_status must be one of: approved, rejected, pending")
    approved_by = str(payload.get("approved_by") or "unknown")
    notes = payload.get("notes")
    now = utc_now()
    conn = get_db()
    try:
        conn.execute("BEGIN")
        row = db_fetchone("SELECT * FROM memory_records WHERE record_id = ?", (record_id,))
        if not row:
            conn.rollback()
            raise APIError(404, "RECORD_NOT_FOUND", f"Record not found: {record_id}")
        # Update record status/approval
        new_status = row["status"]
        if approval_status == "approved":
            new_status = "active"
        elif approval_status == "rejected":
            new_status = "archived"
        conn.execute(
            """
            UPDATE memory_records
            SET approval_status = ?, approved_by = ?, approved_at = ?, status = ?, updated_at = ?
            WHERE record_id = ?
            """,
            (approval_status, approved_by, now, new_status, now, record_id),
        )
        conn.execute(
            """
            INSERT INTO approvals (approval_id, record_id, approval_status, approved_by, approved_at, notes)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (new_id("apr_"), record_id, approval_status, approved_by, now, notes),
        )
        log_audit(record_id, "approval", approved_by, {"approval_status": approval_status, "notes": notes})
        conn.commit()
    except APIError:
        try:
            conn.rollback()
        except Exception:
            pass
        raise
    except Exception:
        conn.rollback()
        raise
    row = db_fetchone("SELECT * FROM memory_records WHERE record_id = ?", (record_id,))
    assert row is not None
    rec = record_from_row(row)
    rec["message"] = f"Record {approval_status}."
    return rec

def create_session_op(payload: Dict[str, Any]) -> Dict[str, Any]:
    context_id = str(payload.get("context_id") or new_id("ctx_"))
    agent_id = str(payload.get("agent_id") or "").strip()
    if not agent_id:
        raise APIError(400, "VALIDATION_ERROR", "agent_id is required")
    project_id = payload.get("project_id")
    title = payload.get("title")
    now = utc_now()
    conn = get_db()
    try:
        conn.execute("BEGIN")
        conn.execute(
            """
            INSERT INTO sessions (context_id, agent_id, project_id, title, created_at, updated_at, status)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (context_id, agent_id, project_id, title, now, now, str(payload.get("status") or "active")),
        )
        conn.execute(
            """
            INSERT INTO events (event_id, context_id, event_type, agent_id, project_id, description, timestamp, record_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (new_id("evt_"), context_id, "session_created", agent_id, project_id, f"Session created: {title or context_id}", now, None),
        )
        conn.commit()
    except sqlite3.IntegrityError as e:
        conn.rollback()
        raise APIError(409, "VALIDATION_ERROR", f"Session already exists or constraint failed: {e}")
    except Exception:
        conn.rollback()
        raise
    row = db_fetchone("SELECT * FROM sessions WHERE context_id = ?", (context_id,))
    assert row is not None
    return row_to_dict(row)


def get_session_op(context_id: str) -> Dict[str, Any]:
    row = db_fetchone("SELECT * FROM sessions WHERE context_id = ?", (context_id,))
    if not row:
        raise APIError(404, "RECORD_NOT_FOUND", f"Session not found: {context_id}")
    session = row_to_dict(row)
    # Include associated events and memory records for convenience
    events = db_fetchall(
        "SELECT * FROM events WHERE context_id = ? ORDER BY timestamp DESC LIMIT 200",
        (context_id,),
    )
    records = db_fetchall(
        "SELECT * FROM memory_records WHERE context_id = ? ORDER BY updated_at DESC LIMIT 200",
        (context_id,),
    )
    session["events"] = [row_to_dict(r) for r in events]
    session["records"] = [record_from_row(r) for r in records]
    return session


def health_op() -> Dict[str, Any]:
    # quick DB check
    db_fetchone("SELECT 1 AS ok")
    return {
        "status": "healthy",
        "service": SERVICE_NAME,
        "version": SERVICE_VERSION,
        "database": "sqlite-wal",
        "uptime_seconds": int(time.time() - START_TIME),
        "db_path": DB_PATH,
        "timestamp": utc_now(),
    }


def stats_op() -> Dict[str, Any]:
    total_records = db_fetchone("SELECT COUNT(*) AS c FROM memory_records")["c"]
    by_type_rows = db_fetchall("SELECT record_type, COUNT(*) AS c FROM memory_records GROUP BY record_type")
    by_status_rows = db_fetchall("SELECT status, COUNT(*) AS c FROM memory_records GROUP BY status")
    by_approval_rows = db_fetchall("SELECT approval_status, COUNT(*) AS c FROM memory_records GROUP BY approval_status")
    sessions = db_fetchone("SELECT COUNT(*) AS c FROM sessions")["c"]
    events = db_fetchone("SELECT COUNT(*) AS c FROM events")["c"]
    versions = db_fetchone("SELECT COUNT(*) AS c FROM versions")["c"]
    conflicts = db_fetchone("SELECT COUNT(*) AS c FROM events WHERE event_type='version_conflict'")["c"]
    pending_approvals = db_fetchone("SELECT COUNT(*) AS c FROM memory_records WHERE approval_status='pending'")["c"]

    db_size = os.path.getsize(DB_PATH) if os.path.exists(DB_PATH) else 0
    wal_path = DB_PATH + "-wal"
    shm_path = DB_PATH + "-shm"
    wal_size = os.path.getsize(wal_path) if os.path.exists(wal_path) else 0
    shm_size = os.path.getsize(shm_path) if os.path.exists(shm_path) else 0

    return {
        "service": SERVICE_NAME,
        "version": SERVICE_VERSION,
        "timestamp": utc_now(),
        "records": {
            "total": total_records,
            "by_type": {r["record_type"]: r["c"] for r in by_type_rows},
            "by_status": {r["status"]: r["c"] for r in by_status_rows},
            "by_approval_status": {r["approval_status"]: r["c"] for r in by_approval_rows},
            "pending_approvals": pending_approvals,
        },
        "sessions": {"total": sessions},
        "events": {"total": events, "conflicts": conflicts},
        "versions": {"total": versions},
        "storage": {
            "db_path": DB_PATH,
            "db_size_bytes": db_size,
            "wal_size_bytes": wal_size,
            "shm_size_bytes": shm_size,
        },
        "backup": {
            "status": "not_configured",
            "last_backup_at": None,
            "note": "Stage 1 local service; use filesystem backup of db/wal files"
        },
    }


# ---------------------------
# Async dispatch (single-writer loop)
# ---------------------------

async def dispatch_op(op_name: str, *args: Any, **kwargs: Any) -> Any:
    assert DB_LOCK is not None
    async with DB_LOCK:
        # All DB operations run on the single asyncio loop thread.
        # This serializes writes (and reads) through one event loop as required.
        op_map = {
            "create_record": create_record_op,
            "get_record": get_record_op,
            "list_records": list_records_op,
            "search_records": search_records_op,
            "update_record": update_record_op,
            "list_versions": list_versions_op,
            "get_conflicts": get_conflicts_op,
            "approval": approval_op,
            "create_session": create_session_op,
            "get_session": get_session_op,
            "health": health_op,
            "stats": stats_op,
        }
        fn = op_map.get(op_name)
        if not fn:
            raise APIError(500, "INTERNAL_ERROR", f"Unknown operation: {op_name}")
        try:
            return fn(*args, **kwargs)
        except APIError:
            raise
        except sqlite3.Error as e:
            raise APIError(500, "DATABASE_ERROR", f"Database error: {e}")


def run_on_loop(coro: "asyncio.Future[Any]") -> Any:
    """Run coroutine on the service's asyncio loop from another thread."""
    assert LOOP is not None
    fut = asyncio.run_coroutine_threadsafe(coro, LOOP)
    return fut.result(timeout=30)

# ---------------------------
# HTTP layer
# ---------------------------

class MemoryServiceHandler(BaseHTTPRequestHandler):
    server_version = "ARTHURCORPMemoryService/1.0"

    def _send_json(self, status: int, payload: Any) -> None:
        body = json_dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,PUT,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, If-Match")
        self.end_headers()
        self.wfile.write(body)

    def _send_error_json(self, status: int, code: str, message: str, details: Optional[Dict[str, Any]] = None) -> None:
        self._send_json(status, error_payload(code, message, details))

    def log_message(self, fmt: str, *args: Any) -> None:
        # Quieter logs; still useful
        sys.stdout.write(f"[memory-service] {self.address_string()} - {fmt % args}\n")
        sys.stdout.flush()

    def _read_json(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or "0")
        raw = self.rfile.read(length) if length > 0 else b""
        if not raw:
            return {}
        try:
            return parse_json_body(raw)
        except ValueError as e:
            raise APIError(400, "VALIDATION_ERROR", str(e))

    def _route(self, method: str) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        qs = parse_qs(parsed.query)

        def q1(name: str, default: Optional[str] = None) -> Optional[str]:
            vals = qs.get(name)
            if not vals:
                return default
            return vals[0]

        try:
            # Health
            if method == "GET" and path == "/api/v1/health":
                result = run_on_loop(dispatch_op("health"))
                return self._send_json(200, result)

            # Stats
            if method == "GET" and path == "/api/v1/stats":
                result = run_on_loop(dispatch_op("stats"))
                return self._send_json(200, result)

            # Create record
            if method == "POST" and path == "/api/v1/memory/records":
                payload = self._read_json()
                result = run_on_loop(dispatch_op("create_record", payload))
                return self._send_json(201, result)

            # List/query records
            if method == "GET" and path == "/api/v1/memory/records":
                filters = {
                    "org_id": q1("org_id"),
                    "project_id": q1("project_id"),
                    "agent_id": q1("agent_id"),
                    "record_type": q1("record_type"),
                    "tag": q1("tag"),
                    "status": q1("status"),
                    "approval_status": q1("approval_status"),
                    "context_id": q1("context_id"),
                    "confidence": q1("confidence"),
                    "page": q1("page", "1"),
                    "page_size": q1("page_size", "50"),
                }
                result = run_on_loop(dispatch_op("list_records", filters))
                return self._send_json(200, result)

            # Search records
            if method == "GET" and path == "/api/v1/memory/search":
                q = q1("q", "") or ""
                project_id = q1("project_id")
                limit_str = q1("limit", "20")
                try:
                    limit = int(limit_str or "20")
                except Exception:
                    raise APIError(400, "VALIDATION_ERROR", "limit must be an integer")
                result = run_on_loop(dispatch_op("search_records", q, project_id, limit))
                return self._send_json(200, result)

            # Conflicts
            if method == "GET" and path == "/api/v1/memory/conflicts":
                result = run_on_loop(dispatch_op("get_conflicts"))
                return self._send_json(200, result)

            # Record subroutes
            parts = [p for p in path.split("/") if p]
            # /api/v1/memory/records/{record_id}
            if len(parts) == 5 and parts[:4] == ["api", "v1", "memory", "records"]:
                record_id = parts[4]
                if method == "GET":
                    result = run_on_loop(dispatch_op("get_record", record_id))
                    return self._send_json(200, result)
                if method == "PUT":
                    payload = self._read_json()
                    if_match = self.headers.get("If-Match")
                    if if_match is None:
                        # also accept JSON field for convenience
                        if_match = payload.get("version")
                    try:
                        if_match_ver = int(if_match) if if_match is not None and str(if_match) != "" else None
                    except Exception:
                        raise APIError(400, "VALIDATION_ERROR", "If-Match must be an integer version")
                    result = run_on_loop(dispatch_op("update_record", record_id, payload, if_match_ver))
                    return self._send_json(200, result)

            # /api/v1/memory/records/{record_id}/versions
            if len(parts) == 6 and parts[:4] == ["api", "v1", "memory", "records"] and parts[5] == "versions":
                record_id = parts[4]
                if method == "GET":
                    result = run_on_loop(dispatch_op("list_versions", record_id))
                    return self._send_json(200, result)

            # /api/v1/memory/approvals/{record_id}
            if len(parts) == 5 and parts[:4] == ["api", "v1", "memory", "approvals"]:
                record_id = parts[4]
                if method == "POST":
                    payload = self._read_json()
                    result = run_on_loop(dispatch_op("approval", record_id, payload))
                    return self._send_json(200, result)

            # Sessions
            if method == "POST" and path == "/api/v1/sessions":
                payload = self._read_json()
                result = run_on_loop(dispatch_op("create_session", payload))
                return self._send_json(201, result)

            if len(parts) == 4 and parts[:3] == ["api", "v1", "sessions"]:
                context_id = parts[3]
                if method == "GET":
                    result = run_on_loop(dispatch_op("get_session", context_id))
                    return self._send_json(200, result)

            # Root help
            if method == "GET" and path in ("/", "/api/v1"):
                return self._send_json(200, {
                    "service": SERVICE_NAME,
                    "version": SERVICE_VERSION,
                    "status": "ok",
                    "endpoints": [
                        "GET /api/v1/health",
                        "GET /api/v1/stats",
                        "POST /api/v1/memory/records",
                        "GET /api/v1/memory/records/{record_id}",
                        "GET /api/v1/memory/records",
                        "GET /api/v1/memory/search?q=",
                        "PUT /api/v1/memory/records/{record_id}",
                        "GET /api/v1/memory/records/{record_id}/versions",
                        "GET /api/v1/memory/conflicts",
                        "POST /api/v1/memory/approvals/{record_id}",
                        "POST /api/v1/sessions",
                        "GET /api/v1/sessions/{context_id}",
                    ],
                })

            return self._send_error_json(404, "NOT_FOUND", f"Endpoint not found: {method} {path}")

        except APIError as e:
            return self._send_error_json(e.status, e.code, e.message, e.details)
        except Exception as e:
            return self._send_error_json(500, "INTERNAL_ERROR", f"Unhandled server error: {e}")

    def do_GET(self) -> None:  # noqa: N802
        self._route("GET")

    def do_POST(self) -> None:  # noqa: N802
        self._route("POST")

    def do_PUT(self) -> None:  # noqa: N802
        self._route("PUT")

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,PUT,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, If-Match")
        self.end_headers()

# ---------------------------
# Startup / shutdown
# ---------------------------

def write_pid_file(pid_path: str) -> None:
    ensure_parent_dir(pid_path)
    with open(pid_path, "w", encoding="utf-8") as f:
        f.write(str(os.getpid()))


def remove_pid_file(pid_path: str) -> None:
    try:
        os.remove(pid_path)
    except FileNotFoundError:
        pass


def pid_is_running(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def check_existing_pid(pid_path: str) -> None:
    if not os.path.exists(pid_path):
        return
    try:
        with open(pid_path, "r", encoding="utf-8") as f:
            pid = int(f.read().strip())
    except Exception:
        return
    if pid_is_running(pid):
        raise SystemExit(f"[memory-service] Already running with PID {pid} (pid file: {pid_path})")


async def async_main(args: argparse.Namespace) -> None:
    global LOOP, DB_CONN, DB_LOCK, DB_PATH
    DB_PATH = os.path.abspath(args.db_path)
    ensure_parent_dir(DB_PATH)
    LOOP = asyncio.get_running_loop()
    DB_LOCK = asyncio.Lock()

    conn = sqlite3.connect(DB_PATH, check_same_thread=False, isolation_level=None)
    conn.row_factory = sqlite3.Row
    init_db(conn)
    DB_CONN = conn

    server = ThreadingHTTPServer((args.host, args.port), MemoryServiceHandler)
    server.daemon_threads = True
    write_pid_file(args.pid_file)

    print(
        f"[memory-service] Started {SERVICE_NAME} v{SERVICE_VERSION} "
        f"on http://{args.host}:{args.port} (db: {DB_PATH}, pid: {os.getpid()})",
        flush=True,
    )

    stop = asyncio.Event()

    def signal_handler() -> None:
        print("[memory-service] Shutdown signal received", flush=True)
        stop.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            LOOP.add_signal_handler(sig, signal_handler)
        except NotImplementedError:
            # Windows fallback (not expected here)
            pass

    try:
        # Serve HTTP in a background thread; all DB ops are dispatched back to this loop.
        http_thread = threading.Thread(target=server.serve_forever, name="memory-http", daemon=True)
        http_thread.start()
        await stop.wait()
    finally:
        print("[memory-service] Shutting down...", flush=True)
        server.shutdown()
        server.server_close()
        try:
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
        except Exception:
            pass
        conn.close()
        DB_CONN = None
        remove_pid_file(args.pid_file)
        print("[memory-service] Shutdown complete", flush=True)


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="ARTHURCORP Central Memory Service")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=DEFAULT_PORT)
    p.add_argument("--db-path", default=DEFAULT_DB_PATH)
    p.add_argument("--pid-file", default=DEFAULT_PID_PATH)
    p.add_argument("--foreground", action="store_true", help="Run in foreground (default behavior)")
    p.add_argument("--render-markdown", action="store_true", help="Render a JSON record as Markdown front-matter and exit")
    p.add_argument("--parse-markdown", action="store_true", help="Parse a Markdown front-matter file to JSON and exit")
    p.add_argument("--input", help="Input file for --render-markdown/--parse-markdown (default: stdin)")
    return p.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)

    if args.render_markdown or args.parse_markdown:
        if args.render_markdown and args.parse_markdown:
            print("ERROR: choose only one of --render-markdown or --parse-markdown", file=sys.stderr)
            return 2
        text = ""
        if args.input:
            with open(args.input, "r", encoding="utf-8") as f:
                text = f.read()
        else:
            text = sys.stdin.read()
        if args.render_markdown:
            record = json.loads(text)
            updated_by = str(record.get("updated_by") or record.get("created_by") or "unknown")
            sys.stdout.write(render_markdown_with_front_matter(record, updated_by))
        else:
            meta, body = parse_markdown_with_front_matter(text)
            sys.stdout.write(json.dumps({"front_matter": meta, "body": body}, ensure_ascii=False, indent=2))
        return 0

    check_existing_pid(args.pid_file)
    try:
        asyncio.run(async_main(args))
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
