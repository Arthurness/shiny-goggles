#!/usr/bin/env python3
"""
ARTHURCORP Control Centre — Memory Management Dashboard (Stage 3)

Serves a memory management dashboard on port 4110 that aggregates:
- Memory health indicators (service status, uptime, DB stats)
- Agent memory-loading status per agent (via agent_memory_loader)
- Pending approvals and conflicts (via memory service REST API)
- Audit history

Uses only Python standard library.
"""

import json
import os
import sys
import threading
import urllib.request
import urllib.error
from datetime import datetime, timezone
from http.server import HTTPServer, BaseHTTPRequestHandler
from socketserver import ThreadingMixIn

# Add memory service path for agent_memory_loader
sys.path.insert(0, "/root/ai-workspace/project-zero/memory_service")
import agent_memory_loader

MEMORY_SERVICE_URL = "http://127.0.0.1:4105/api/v1"
DASHBOARD_PORT = 4111
WORKSPACE = "/root/ai-workspace"
AGENT_IDS = ["opencode", "aider", "pi", "deepseek-harness", "cline"]

# ── Memory Service Client ──────────────────────────────────────────────────

class MemoryServiceClient:
    """Minimal client for the central memory service REST API."""

    def __init__(self, base_url: str = MEMORY_SERVICE_URL, timeout: int = 8):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _get(self, path: str):
        url = f"{self.base_url}{path}"
        try:
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read().decode())
        except Exception as e:
            return {"_error": str(e)}

    def health(self):
        return self._get("/health")

    def stats(self):
        return self._get("/stats")

    def conflicts(self):
        return self._get("/memory/conflicts")

    def records(self, **filters):
        params = "&".join(f"{k}={v}" for k, v in filters.items() if v)
        url = f"{self.base_url}/memory/records"
        if params:
            url += "?" + params
        return self._get(url)

    def search(self, q, limit=20):
        return self._get(f"/memory/search?q={q}&limit={limit}")


client = MemoryServiceClient()


# ── Data Aggregation ───────────────────────────────────────────────────────

def fetch_dashboard_data() -> dict:
    """Aggregate all dashboard data from the memory service and agent loader."""
    health = client.health()
    stats = client.stats()
    conflicts = client.conflicts()

    # Agent memory-loading status via agent_memory_loader
    agent_status = agent_memory_loader.get_memory_status()

    # Per-agent loading check (attempt to load memory for each agent)
    agents = []
    for agent_id in AGENT_IDS:
        mem = agent_memory_loader.load_agent_memory(agent_id, "project-zero")
        layers = mem.get("layers", {})
        agent_info = {
            "agent_id": agent_id,
            "service_available": mem.get("service_available", False),
            "org": layers.get("organization", {}),
            "project": layers.get("project", {}),
            "agent": layers.get("agent", {}),
        }
        # Determine load status
        org_layer = agent_info["org"]
        proj_layer = agent_info["project"]
        ag_layer = agent_info["agent"]
        org_ok = (org_layer.get("count", 0) > 0) if org_layer.get("source") == "memory_service" else bool(org_layer.get("record"))
        proj_ok = (proj_layer.get("count", 0) > 0) if proj_layer.get("source") == "memory_service" else bool(proj_layer.get("record"))
        ag_ok = (ag_layer.get("count", 0) > 0) if ag_layer.get("source") == "memory_service" else bool(ag_layer.get("record"))
        agent_info["layers_loaded"] = {
            "organization": org_ok,
            "project": proj_ok,
            "agent": ag_ok,
        }
        agent_info["all_loaded"] = org_ok and proj_ok and ag_ok
        agents.append(agent_info)

    # Pending approvals from stats
    pending_approvals = 0
    if isinstance(stats, dict) and not stats.get("_error"):
        pending_approvals = stats.get("records", {}).get("pending_approvals", 0)

    # Conflicts list
    conflict_list = []
    conflict_total = 0
    if isinstance(conflicts, dict) and not conflicts.get("_error"):
        conflict_list = conflicts.get("conflicts", [])
        conflict_total = conflicts.get("total", 0)

    # Recent records (audit-ish view: latest records)
    recent_records = []
    recs = client.records(record_type="agent_memory", status="active", page_size=10)
    if isinstance(recs, dict) and not recs.get("_error"):
        recent_records = recs.get("records", [])[:10]

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "service": {
            "url": MEMORY_SERVICE_URL,
            "health": health,
            "stats": stats,
        },
        "agents": agents,
        "conflicts": {
            "total": conflict_total,
            "items": conflict_list,
        },
        "pending_approvals": pending_approvals,
        "recent_records": recent_records,
    }


# ── HTML Dashboard ─────────────────────────────────────────────────────────

def status_badge(value: bool) -> str:
    if value:
        return '<span class="badge ok">OK</span>'
    return '<span class="badge err">FAIL</span>'

def layer_status(layer: dict) -> str:
    src = layer.get("source", "unknown")
    if src == "memory_service":
        count = layer.get("count", 0)
        return f"service ({count} records)"
    rec = layer.get("record")
    if rec:
        return f"local file ({len(rec.get('content',''))} chars)"
    return "none"

def render_dashboard(data: dict) -> str:
    health = data["service"].get("health", {}) or {}
    stats = data["service"].get("stats", {}) or {}
    agents = data.get("agents", [])
    conflicts = data.get("conflicts", {})
    pending = data.get("pending_approvals", 0)
    recent = data.get("recent_records", [])
    generated = data.get("generated_at", "")

    # Service health summary
    svc_ok = not health.get("_error")
    svc_status = health.get("status", "unknown") if svc_ok else "unreachable"
    uptime = health.get("uptime_seconds", "—")
    db_path = health.get("db_path", "—")

    # Stats summary
    rec_stats = stats.get("records", {}) if isinstance(stats, dict) and not stats.get("_error") else {}
    total_records = rec_stats.get("total", "—")
    by_type = rec_stats.get("by_type", {})
    by_status = rec_stats.get("by_status", {})
    by_approval = rec_stats.get("by_approval_status", {})
    storage = stats.get("storage", {}) if isinstance(stats, dict) and not stats.get("_error") else {}
    db_size = storage.get("db_size_bytes", "—")
    wal_size = storage.get("wal_size_bytes", "—")

    # Agent rows
    agent_rows = ""
    for a in agents:
        aid = a["agent_id"]
        layers = a["layers_loaded"]
        all_ok = a["all_loaded"]
        agent_rows += f"""
        <tr>
            <td><strong>{aid}</strong></td>
            <td>{status_badge(a['service_available'])}</td>
            <td>{status_badge(layers['organization'])}</td>
            <td>{status_badge(layers['project'])}</td>
            <td>{status_badge(layers['agent'])}</td>
            <td>{status_badge(all_ok)}</td>
        </tr>
        """

    # Conflicts rows
    conflict_rows = ""
    conflict_items = conflicts.get("items", [])
    if conflict_items:
        for c in conflict_items:
            conflict_rows += f"""
            <tr>
                <td>{c.get('record_id','—')}</td>
                <td>{c.get('agent_id','—')}</td>
                <td>{c.get('description','—')[:120]}</td>
                <td>{c.get('timestamp','—')}</td>
                <td>v{c.get('current_version','—')}</td>
            </tr>
            """
    else:
        conflict_rows = '<tr><td colspan="5">No conflicts.</td></tr>'

    # Recent records rows
    recent_rows = ""
    if recent:
        for r in recent:
            recent_rows += f"""
            <tr>
                <td>{r.get('record_id','—')}</td>
                <td>{r.get('record_type','—')}</td>
                <td>{r.get('agent_id','—')}</td>
                <td>{r.get('title','—')[:80]}</td>
                <td>v{r.get('version','—')}</td>
                <td>{r.get('status','—')}</td>
                <td>{r.get('approval_status','—')}</td>
            </tr>
            """
    else:
        recent_rows = '<tr><td colspan="7">No recent agent memory records.</td></tr>'

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>ARTHURCORP Control Centre — Memory Management</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
    margin: 0; padding: 24px; background: #0f172a; color: #e2e8f0;
  }}
  h1 {{
    font-size: 24px; margin: 0 0 8px 0; color: #38bdf8;
    display: flex; align-items: center; gap: 10px;
  }}
  h2 {{
    font-size: 18px; margin: 24px 0 12px 0; color: #94a3b8;
    border-bottom: 1px solid #334155; padding-bottom: 6px;
  }}
  .subtitle {{ color: #64748b; font-size: 13px; margin-bottom: 24px; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 16px; margin-bottom: 24px; }}
  .card {{
    background: #1e293b; border: 1px solid #334155; border-radius: 10px;
    padding: 16px; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.3);
  }}
  .card h3 {{ margin: 0 0 12px 0; font-size: 14px; color: #94a3b8; text-transform: uppercase; letter-spacing: 0.05em; }}
  .stat {{ font-size: 28px; font-weight: 700; color: #38bdf8; margin: 6px 0; }}
  .stat small {{ font-size: 12px; color: #64748b; font-weight: 400; }}
  .stat-row {{ display: flex; justify-content: space-between; font-size: 13px; margin: 4px 0; color: #cbd5e1; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 12px; background: #1e293b; border: 1px solid #334155; border-radius: 8px; overflow: hidden; }}
  th {{ background: #0f172a; color: #94a3b8; font-size: 12px; text-align: left; padding: 10px 12px; text-transform: uppercase; letter-spacing: 0.05em; }}
  td {{ padding: 10px 12px; font-size: 13px; color: #e2e8f0; border-bottom: 1px solid #334155; }}
  tr:last-child td {{ border-bottom: none; }}
  tr:hover td {{ background: #334155; }}
  .badge {{ display: inline-block; padding: 2px 8px; border-radius: 12px; font-size: 11px; font-weight: 700; text-transform: uppercase; }}
  .badge.ok {{ background: #166534; color: #bbf7d0; }}
  .badge.err {{ background: #991b1b; color: #fecaca; }}
  .muted {{ color: #64748b; }}
  .refresh {{ margin-top: 16px; }}
  button {{
    background: #38bdf8; color: #0f172a; border: none; padding: 8px 16px;
    border-radius: 6px; font-weight: 600; cursor: pointer;
  }}
  button:hover {{ background: #7dd3fc; }}
  .footer {{ margin-top: 32px; font-size: 11px; color: #64748b; border-top: 1px solid #334155; padding-top: 12px; }}
</style>
</head>
<body>

<h1>🧠 ARTHURCORP Control Centre — Memory Management</h1>
<div class="subtitle">Central Memory Service (port 4105) &bull; Dashboard (port {DASHBOARD_PORT}) &bull; Generated {generated}</div>

<div class="grid">
  <div class="card">
    <h3>Service Status</h3>
    <div class="stat">{status_badge(svc_ok)} {svc_status}</div>
    <div class="stat-row"><span>Uptime:</span> <span>{uptime}s</span></div>
    <div class="stat-row"><span>Database:</span> <span class="muted">{db_path}</span></div>
    <div class="stat-row"><span>Endpoint:</span> <span class="muted">{MEMORY_SERVICE_URL}</span></div>
  </div>

  <div class="card">
    <h3>Memory Records</h3>
    <div class="stat">{total_records}</div>
    <div class="stat-row"><span>By type:</span> <span class="muted">{json.dumps(by_type)}</span></div>
    <div class="stat-row"><span>By status:</span> <span class="muted">{json.dumps(by_status)}</span></div>
    <div class="stat-row"><span>Pending approvals:</span> <span style="color:#fbbf24;"><strong>{pending}</strong></span></div>
    <div class="stat-row"><span>Storage:</span> <span class="muted">{db_size} bytes DB / {wal_size} bytes WAL</span></div>
  </div>

  <div class="card">
    <h3>Conflicts</h3>
    <div class="stat">{conflicts.get('total', 0)}</div>
    <div class="stat-row"><span>Endpoint:</span> <span class="muted">GET /api/v1/memory/conflicts</span></div>
    <div class="stat-row"><span>Resolution:</span> <span class="muted">Hermes (optimistic locking)</span></div>
  </div>

  <div class="card">
    <h3>Agent Memory Loading</h3>
    <div class="stat">{sum(1 for a in agents if a['all_loaded'])}/{len(agents)} loaded</div>
    <div class="stat-row"><span>Source:</span> <span class="muted">agent_memory_loader.py</span></div>
    <div class="stat-row"><span>Mode:</span> <span class="muted">service + local fallback</span></div>
  </div>
</div>

<h2>Agent Memory-Loading Status</h2>
<table>
  <thead>
    <tr><th>Agent</th><th>Service</th><th>Organization</th><th>Project</th><th>Agent (Individual)</th><th>All Layers</th></tr>
  </thead>
  <tbody>{agent_rows}</tbody>
</table>

<h2>Pending Approvals &amp; Conflicts</h2>
<table>
  <thead>
    <tr><th>Record ID</th><th>Agent</th><th>Description</th><th>Timestamp</th><th>Version</th></tr>
  </thead>
  <tbody>{conflict_rows}</tbody>
</table>

<h2>Recent Agent Memory Records</h2>
<table>
  <thead>
    <tr><th>Record ID</th><th>Type</th><th>Agent</th><th>Title</th><th>Version</th><th>Status</th><th>Approval</th></tr>
  </thead>
  <tbody>{recent_rows}</tbody>
</table>

<div class="refresh">
  <button onclick="location.reload()">Refresh</button>
</div>

<div class="footer">
  ARTHURCORP — PROJECT ZERO Stage 3 &bull; Memory Management Dashboard &bull; Powered by agent_memory_loader.py + central memory service (port 4105)
</div>

</body>
</html>"""
    return html


# ── HTTP Server ────────────────────────────────────────────────────────────

class ThreadingHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class DashboardHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?")[0].rstrip("/") or "/"

        if path == "/" or path == "/dashboard":
            try:
                data = fetch_dashboard_data()
                html = render_dashboard(data)
                body = html.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except Exception as e:
                body = f"Dashboard error: {e}".encode("utf-8")
                self.send_response(500)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        elif path == "/api/data":
            try:
                data = fetch_dashboard_data()
                body = json.dumps(data).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except Exception as e:
                body = json.dumps({"error": str(e)}).encode("utf-8")
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        elif path == "/health":
            body = json.dumps({"status": "healthy", "dashboard_port": DASHBOARD_PORT}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        else:
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()

    def log_message(self, format, *args):
        sys.stdout.write(f"[memory-dashboard] {self.address_string()} - {format % args}\n")
        sys.stdout.flush()


def main():
    server = ThreadingHTTPServer(("127.0.0.1", DASHBOARD_PORT), DashboardHandler)
    print(f"[memory-dashboard] ARTHURCORP Control Centre Memory Dashboard on http://127.0.0.1:{DASHBOARD_PORT}", flush=True)
    print(f"[memory-dashboard] Memory service: {MEMORY_SERVICE_URL}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[memory-dashboard] Shutting down...", flush=True)
        server.shutdown()


if __name__ == "__main__":
    main()
