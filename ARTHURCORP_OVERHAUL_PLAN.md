# ARTHURCORP WORKSHOP — COMPREHENSIVE OVERHAUL PLAN
**Target:** 40+ specific, actionable improvements across 7 categories
**Status:** All 5 specialist agents operational — ready for parallel execution
**Authority:** Hermes (PM) → Arthur (Owner)

---

## CATEGORY 1: CORE INFRASTRUCTURE (6 items)

### 1.1 Multi-Provider Inference Registry
**Problem:** Single NVIDIA provider = total outage if rate-limited/down
**Solution:** Implement provider registry with NVIDIA + Groq + Gemini + local fallback
**Technical:** Extend `providers/README.md` registry; add `ProviderProfile` ABC; circuit-breaker per provider; automatic failover with health checks
**Agent:** DeepSeek Harness (architecture) + OpenCode (implementation)

### 1.2 Local Model Fallback (GGUF/llama.cpp)
**Problem:** No inference when cloud APIs unavailable
**Solution:** Bundle quantized models (Nemotron-3-8B, Qwen2.5-7B) via llama.cpp server on port 4107
**Technical:** `llama-cpp-python` + GGUF models in `/models/local/`; auto-start on cloud failure; configurable via `config.yaml`
**Agent:** OpenCode + Pi (setup scripts)

### 1.3 Memory Service Implementation (Stage 1)
**Problem:** File-based memory = race conditions, no search, no versioning
**Solution:** SQLite WAL + REST API on port 4105 per `/root/ai-workspace/project-zero/API_CONTRACT.md`
**Technical:** Single-writer daemon; FTS5 full-text search; optimistic locking; atomic writes; TTL + retention policies
**Agent:** OpenCode (primary) + Aider (reliability) + Pi (integration tests)

### 1.4 Unified Agent Bridge Base Class
**Problem:** 5 bridges with 80% duplicate code (memory loading, error handling, A2A protocol)
**Solution:** Abstract `AgentBridge` base class in `/root/ai-workspace/bridges/base.py`; each bridge inherits + overrides only `execute_task()`
**Technical:** Template method pattern; shared `load_memory()`, `handle_provider_error()`, `send_a2a_response()`; reduces bridge code by ~60%
**Agent:** Aider (refactoring) + Pi (validation)

### 1.5 Bridge Health Endpoint Standardization
**Problem:** Each bridge has ad-hoc `/health`; no unified monitoring
**Solution:** Standard `/health` → `{status, provider, latency_ms, memory_loaded, version}`; `/ready` for startup probes
**Technical:** Add to base class; LIFELINE supervisor polls all 5; Control Centre consumes
**Agent:** Pi + DeepSeek Harness (contract design)

### 1.6 Workshop Startup Orchestration (systemd-style)
**Problem:** `start-workshop.sh` is fragile bash; no dependency ordering, no restart policies
**Solution:** Python orchestrator with DAG: OpenCode server → A2A bridges → LIFELINE → Control Centre → Hermes
**Technical:** `workshop_orchestrator.py` with `asyncio`; health-gated startup; exponential backoff restart; PID file management
**Agent:** OpenCode + Pi

---

## CATEGORY 2: AGENT CAPABILITY ENHANCEMENTS (7 items)

### 2.1 OpenCode: Session Persistence & Git Integration
**Problem:** Sessions lost on bridge restart; no git awareness
**Solution:** Persist OpenCode session IDs to memory service; auto-commit on task completion; branch per task
**Technical:** Extend `opencode-a2a-bridge.py` session management; `git worktree` per context_id
**Agent:** OpenCode

### 2.2 Aider: Multi-File Refactoring & Test Generation
**Problem:** Single-file edits only; no test awareness
**Solution:** Aider `--map-tokens` + repo-map for cross-file changes; auto-generate pytest for modified functions
**Technical:** Bridge passes `--map-tokens 2048`; post-edit hook runs `pytest --collect-only` on changed files
**Agent:** Aider

### 2.3 Pi: LSP Integration & Type Checking
**Problem:** No IDE-level intelligence (no goto-def, no type hints)
**Solution:** Integrate `pyright`/`basedpyright` LSP; expose `pi lsp` subcommand; bridge calls LSP for diagnostics
**Technical:** `python-lsp-server` + `pyright`; bridge caches diagnostics per file; returns typed analysis
**Agent:** Pi

### 2.4 DeepSeek Harness: Structured Reasoning Output
**Problem:** Free-text reasoning hard to parse/validate
**Solution:** Enforce JSON schema for reasoning: `{problem, hypotheses, evidence, conclusion, confidence}`
**Technical:** System prompt injection; bridge validates schema; rejects malformed; auto-retries
**Agent:** DeepSeek Harness

### 2.5 Cline: Browser Automation & E2E Testing
**Problem:** No web/browser capability
**Solution:** Integrate Playwright (via Python) for browser tasks; `cline browse` subcommand
**Technical:** `playwright-python` in Cline venv; bridge spawns headless Chromium; returns DOM/text/screenshots
**Agent:** Cline + Pi (Playwright setup on ARM64)

### 2.6 All Agents: Skill/Plugin Auto-Loading
**Problem:** Skills manually installed; no discovery
**Solution:** Bridge scans `/root/.hermes/skills/` + `/root/ai-workspace/skills/` on startup; injects relevant skills into prompt
**Technical:** Skill manifest (`skill.yaml`); capability matching via embeddings; lazy-load
**Agent:** Hermes (design) + OpenCode (impl)

### 2.7 All Agents: Streaming Responses
**Problem:** Blocking HTTP = long waits for complex tasks
**Solution:** SSE/WebSocket streaming from bridges; Hermes renders incrementally
**Technical:** `asyncio` + `aiohttp` in bridges; `Transfer-Encoding: chunked`; TUI/CLI consume streams
**Agent:** OpenCode + Hermes

---

## CATEGORY 3: MEMORY & KNOWLEDGE SYSTEMS (6 items)

### 3.1 Vector Memory Layer (Embeddings + Semantic Search)
**Problem:** Keyword search only; misses conceptual matches
**Solution:** `sentence-transformers` + SQLite-VSS or FAISS index; embed all memory records; hybrid search (BM25 + vector)
**Technical:** Background indexer daemon; incremental updates; per-agent + shared collections; cosine similarity threshold
**Agent:** OpenCode + DeepSeek Harness (model selection)

### 3.2 Memory Graph & Relationships
**Problem:** Memories isolated; no cross-reference
**Solution:** Graph edges: `references`, `supersedes`, `contradicts`, `elaborates`, `depends_on`; Neo4j-lite or SQLite graph
**Technical:** Auto-extract relationships via NER + LLM; `memory link <id1> <relation> <id2>` CLI; visualization in UI
**Agent:** DeepSeek Harness (extraction) + Pi (graph DB)

### 3.3 Project Memory Isolation & Sharing
**Problem:** All projects share same memory namespace
**Solution:** `project_id` scoping; default `project-zero`; explicit `share_with: [project_ids]`; per-project retention
**Technical:** Memory service API adds `project_id` to all queries; default from env; bridges pass context
**Agent:** OpenCode (service) + Aider (migration)

### 3.4 Automatic Memory Capture (Event-Driven)
**Problem:** Agents must manually emit `<<<MEMORY_UPDATE>>>`
**Solution:** Hook into bridge response parser; auto-detect decisions, discoveries, errors; propose memory records for agent approval
**Technical:** LLM classifier on response stream; `proposed_memory` field in A2A response; agent confirms/rejects
**Agent:** Hermes (design) + OpenCode (impl) + all agents (training)

### 3.5 Memory Audit & Quality Scoring
**Problem:** Stale/duplicate/low-value memories accumulate
**Solution:** DeepSeek Harness runs periodic audit: relevance score, duplication detection, staleness, contradiction check
**Technical:** Cron job (port 4104); emits `audit_report`; auto-archive low-score; CLI `hermes memory audit`
**Agent:** DeepSeek Harness + Pi (scheduler)

### 3.6 Knowledge Distillation Pipeline
**Problem:** Raw memories not synthesized into reusable patterns
**Solution:** Weekly distillation: cluster memories → extract patterns → write `SHARED_KNOWLEDGE.md` + skill templates
**Technical:** Embedding clustering (HDBSCAN); LLM synthesis; human review gate; publishes to plugin catalog
**Agent:** DeepSeek Harness + Hermes

---

## CATEGORY 4: OBSERVABILITY & MONITORING (5 items)

### 4.1 Unified Metrics Pipeline (Prometheus + Grafana)
**Problem:** No metrics; LIFELINE dashboard is custom/limited
**Solution:** `/metrics` on each bridge + supervisor; Prometheus scrape; Grafana dashboards
**Technical:** `prometheus-client` in Python bridges; `node_exporter` for system; pre-built dashboards per agent type
**Agent:** Pi + OpenCode

### 4.2 Distributed Tracing (OpenTelemetry)
**Problem:** No visibility into multi-agent task flows
**Solution:** W3C TraceContext propagation via A2A `contextId`; spans for bridge→agent→inference→response
**Technical:** `opentelemetry-python` in bridges; Jaeger/OTel collector on port 4317; trace UI in Control Centre
**Agent:** OpenCode + DeepSeek Harness

### 4.3 Structured Logging + Log Aggregation
**Problem:** Logs scattered in `/logs/*.log`; no query
**Solution:** JSON logs → Loki (port 3100); labels: `agent`, `level`, `task_id`, `provider`; Grafana LogQL
**Technical:** `python-json-logger` in bridges; Loki + Promtail; retention 30d
**Agent:** Pi + Aider

### 4.4 Alerting & Incident Response
**Problem:** No alerts; manual detection
**Solution:** Alertmanager rules: bridge down, provider latency >10s, error rate >5%, memory service lag
**Technical:** Prometheus rules → Alertmanager → webhook → Hermes notification (Slack/Discord/Telegram)
**Agent:** Pi + Hermes (notification routing)

### 4.5 Cost & Usage Tracking
**Problem:** No visibility into API token spend
**Solution:** Track tokens per agent/task/project; daily/monthly budgets; alerts at 80%
**Technical:** Middleware in bridges counts `usage` from provider responses; SQLite `cost_events` table; Control Centre charts
**Agent:** DeepSeek Harness (analysis) + OpenCode (impl)

---

## CATEGORY 5: DEVELOPER EXPERIENCE & TOOLING (6 items)

### 5.1 Hermes CLI: `hermes workshop` Command Suite
**Problem:** Workshop management scattered across scripts
**Solution:** `hermes workshop start|stop|restart|status|logs|scale|doctor` — single entry point
**Technical:** Click/Typer CLI; talks to orchestrator API; `doctor` runs health checks on all components
**Agent:** OpenCode + Hermes

### 5.2 Interactive Task Board (Kanban in TUI)
**Problem:** Task tracking in memory files only
**Solution:** TUI kanban: Backlog → Assigned → In Progress → Review → Done; drag-drop; per-agent swimlanes
**Technical:** `textual` TUI; persists to memory service; WebSocket sync with Control Centre
**Agent:** Pi + Hermes (TUI expertise)

### 5.3 Agent REPL / Debug Console
**Problem:** Can't interactively debug agent behavior
**Solution:** `hermes agent shell <agent>` — REPL with bridge context; inspect memory, replay tasks, inject prompts
**Technical:** PTY + bridge HTTP API; history; autocomplete; breakpoints
**Agent:** Hermes + OpenCode

### 5.4 Automated Test Harness (E2E + Contract)
**Problem:** No regression testing for bridges
**Solution:** `pytest` suite: contract tests (A2A protocol), integration (full task flow), chaos (provider failure)
**Technical:** `tests/bridges/` mirror structure; temp `HERMES_HOME` per test; Hypothesis for property tests
**Agent:** Pi + Aider

### 5.5 Bridge Configuration Hot-Reload
**Problem:** Config changes require bridge restart
**Solution:** `SIGHUP` → reload `config.yaml` + `models.json` without dropping connections
**Technical:** Signal handler in base class; atomic config swap; zero-downtime
**Agent:** Aider + Pi

### 5.6 Documentation Auto-Generation
**Problem:** Docs drift from code
**Solution:** `hermes docs generate` → OpenAPI from bridge endpoints, agent cards, memory schema, CLI help
**Technical:** `pydantic` models → OpenAPI 3.1; `mkdocstrings` for Python; publishes to `apps/docs/`
**Agent:** Pi + Hermes

---

## CATEGORY 6: SECURITY & RESILIENCE (5 items)

### 6.1 Secret Management (No Plaintext Keys)
**Problem:** API keys in `models.json`, `.env`, bridge code
**Solution:** HashiCorp Vault dev mode or `age`-encrypted secrets; bridges decrypt at runtime via `secret_ref`
**Technical:** `age` (rage) for file encryption; `VAULT_ADDR` env; key rotation CLI
**Agent:** Aider (security) + DeepSeek Harness (threat model)

### 6.2 Rate-Limit Evasion & Quota Management
**Problem:** NVIDIA 429 kills all agents simultaneously
**Solution:** Per-provider token bucket; request queuing; priority lanes (critical > normal > background); quota borrowing
**Technical:** `asyncio` semaphore + leaky bucket in provider registry; LIFELINE coordinates global budget
**Agent:** DeepSeek Harness (algorithm) + OpenCode (impl)

### 6.3 Bridge Sandboxing (gVisor/Firecracker)
**Problem:** Bridges run as root; arbitrary code execution risk
**Solution:** Each bridge in isolated container (gVisor runsc) or microVM (Firecracker); seccomp profile
**Technical:** `containerd` + gVisor; network namespace per bridge; read-only rootfs; capability drop
**Agent:** OpenCode + Pi

### 6.4 Audit Logging & Tamper-Evidence
**Problem:** No record of who did what when
**Solution:** Append-only audit log (Sigstore/Transparency Log); all memory writes, config changes, task delegations
**Technical:** `rekor` client; Merkle tree; `hermes audit verify` CLI
**Agent:** Aider + DeepSeek Harness

### 6.5 Disaster Recovery & Backup Automation
**Problem:** No backup strategy for memory, config, models
**Solution:** Daily encrypted snapshots to S3-compatible (MinIO local + cloud); point-in-time recovery; DR runbook
**Technical:** `restic` + `rclone`; cron in LIFELINE; `hermes backup restore --date` CLI; quarterly DR test
**Agent:** Pi + OpenCode

---

## CATEGORY 7: UNIFIED UI / CONTROL CENTRE (5 items)

### 7.1 Real-Time Agent Grid Dashboard
**Problem:** Current Control Centre (port 4110) is basic health monitor
**Solution:** Single-page React/Vue dashboard: agent cards (status, latency, queue, last task), live log tail, task timeline
**Technical:** `FastAPI` + `WebSocket` backend; `Svelte`/`Vue 3` frontend; served from Control Centre port 4110; dark theme
**Agent:** OpenCode (backend) + Cline (frontend) + Hermes (UX)

### 7.2 Visual Task Flow Builder
**Problem:** Complex multi-agent tasks planned in text
**Solution:** Drag-drop DAG builder: nodes=agents, edges=dependencies; exports to Hermes task plan JSON
**Technical:** `Vue Flow`/`React Flow`; validates agent capabilities; saves to project memory; versioned
**Agent:** Cline (frontend) + DeepSeek Harness (validation logic)

### 7.3 Memory Browser & Editor
**Problem:** Memory files edited via CLI only
**Solution:** Searchable, filterable memory UI: org/project/agent/session tabs; inline edit with diff; graph view toggle
**Technical:** Virtualized list (10k+ records); FTS5 + vector search; optimistic UI; conflict detection
**Agent:** Cline (frontend) + OpenCode (API)

### 7.4 Live Collaboration & Annotation
**Problem:** No way to discuss tasks in context
**Solution:** Per-task comment thread; @mention agents; inline annotations on code/memory; notifications
**Technical:** WebSocket rooms per `contextId`; markdown comments; agent can post status updates
**Agent:** Hermes (design) + Cline (frontend) + OpenCode (backend)

### 7.5 Mobile-Responsive PWA
**Problem:** Dashboard desktop-only
**Solution:** PWA manifest; offline-capable (service worker); push notifications for alerts; touch-optimized
**Technical:** `vite-plugin-pwa`; `workbox`; `web-push` via Hermes gateway; installable on Android/iOS
**Agent:** Cline + Hermes (mobile connector)

---

## EXECUTION STRATEGY

### Phase 1 (Week 1-2): Foundation
1. Multi-provider inference registry (1.1)
2. Unified bridge base class (1.4)
3. Memory service Stage 1 (1.3)
4. Workshop orchestrator (1.6)
5. Bridge health standardization (1.5)

### Phase 2 (Week 3-4): Agent Power-Ups
6-12. All 7 capability enhancements (2.1-2.7) — parallel per agent

### Phase 3 (Week 5-6): Knowledge & Observability
13-18. Memory systems (3.1-3.6)
19-23. Observability (4.1-4.5)

### Phase 4 (Week 7-8): DX & Security
24-29. Developer experience (5.1-5.6)
30-34. Security & resilience (6.1-6.5)

### Phase 5 (Week 9-10): UI Platform
35-39. Control Centre v2 (7.1-7.5)

### Phase 6 (Ongoing): Hardening
40+. Load testing, chaos engineering, documentation, plugin catalog publication

---

## RESOURCE ALLOCATION (2 agents parallel max)

| Agent | Primary Owner | Capacity |
|-------|---------------|----------|
| OpenCode | Infrastructure, bridges, backend | 40% |
| Aider | Refactoring, security, git, reliability | 20% |
| Pi | Testing, scripting, LSP, monitoring, docs | 15% |
| DeepSeek Harness | Architecture, reasoning, memory graphs, algorithms | 15% |
| Cline | Frontend, UI, browser, PWA, DX | 10% |

**Hermes:** Orchestration, reviews, integration, Arthur communication (100% management)

---

## SUCCESS CRITERIA

- [ ] All 5 agents hot-swappable, zero-downtime config reload
- [ ] <1s bridge health check; <500ms memory query (p95)
- [ ] 99.9% task success rate with provider failover
- [ ] Zero plaintext secrets in repo/runtime
- [ ] Control Centre loads <2s; real-time updates <100ms
- [ ] Full DR recovery <15min RTO, <1hr RPO
- [ ] 40+ overhaul items delivered, tested, documented

---

**Next Step:** Arthur approval → Hermes creates detailed task breakdown → Parallel execution begins