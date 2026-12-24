# ARTHURCORP WORKSHOP OVERHAUL PLAN
## Comprehensive Infrastructure Modernisation & Expansion

**Version:** 1.0
**Date:** 2026-12-16
**Author:** Pi (Lightweight Coding & Technical Specialist)
**Status:** Draft — Awaiting Hermes Review & Arthur Approval

---

## EXECUTIVE SUMMARY

This plan defines **47 specific, actionable items** across 7 categories to modernise the ARTHURCORP AI workshop from its current state (6 agents, basic memory service, LIFELINE resilience, Control Centre dashboard) into a production-grade, self-healing, observable, and developer-friendly multi-agent orchestration platform.

**Current Baseline (Dec 2026):**
- 6 agents via A2A bridges (ports 4100–4103, 4106)
- Central Memory Service (SQLite WAL, port 4105) — Stage 1 complete
- LIFELINE Supervisor (port 4104) — Stages 1–7 complete
- Control Centre (port 4110) — Basic dashboards
- PROJECT ZERO — Stages 0, 1, 1b, 1c complete; Stages 2–6 in progress

**Target State:**
- Zero-downtime deployments, auto-scaling agent pools
- Full observability stack (metrics, logs, traces)
- Multi-provider inference with intelligent routing
- Self-service developer portal for agent management
- Automated memory governance with policy engine
- Security-hardened with audit trails and secrets management

---

## CATEGORY 1: CORE INFRASTRUCTURE IMPROVEMENTS (8 items)

### 1.1 Containerise All Services with Podman/Docker Compose
**Technical Approach:** Create `docker-compose.yml` defining all services (6 A2A bridges, Memory Service, LIFELINE Supervisor, Control Centre, OpenCode server) as containers. Use multi-stage builds for bridges. Mount `/root/ai-workspace` as shared volume. Add healthchecks for each service. Generate via `podman-compose` or `docker-compose`.
**Files:** `docker-compose.yml`, `Dockerfile.bridge`, `Dockerfile.memory-service`, `Dockerfile.lifeline`, `Dockerfile.control-centre`, `.dockerignore`
**Effort:** 3 days | **Priority:** P0

### 1.2 Implement Service Mesh with Traefik/NGINX Reverse Proxy
**Technical Approach:** Deploy Traefik as edge router with automatic service discovery via Docker labels. Configure TLS termination (self-signed for local, ACME for exposed). Add rate limiting, circuit breaker middleware, and request/response logging. Route `/api/memory/*` → Memory Service, `/api/lifeline/*` → Supervisor, `/api/agents/*` → A2A bridges.
**Files:** `traefik.yml`, `docker-compose.yml` (labels), `certs/` (generated)
**Effort:** 2 days | **Priority:** P0

### 1.3 Centralised Configuration with etcd/Consul + Confd
**Technical Approach:** Replace scattered env vars and hardcoded paths with etcd key-value store. Use `confd` templates to generate bridge configs, supervisor configs, and dashboard configs at startup. Keys: `/arthurcorp/agents/*/config`, `/arthurcorp/memory-service/config`, `/arthurcorp/lifeline/config`, `/arthurcorp/control-centre/config`.
**Files:** `confd/templates/*.tmpl`, `confd/conf.d/*.toml`, `scripts/bootstrap-config.sh`
**Effort:** 2 days | **Priority:** P1

### 1.4 Structured Logging Pipeline (Loki + Promtail + Grafana)
**Technical Approach:** Deploy Grafana Loki for log aggregation. Install Promtail on each container/host to ship JSON logs with labels (`agent`, `service`, `level`, `trace_id`). Add structured logging to all bridges (`{"level":"info","agent":"opencode","trace_id":"...","msg":"..."}`). Create Grafana dashboards for per-agent log search.
**Files:** `promtail-config.yml`, `loki-config.yml`, `grafana/dashboards/logs-*.json`
**Effort:** 2 days | **Priority:** P1

### 1.5 Distributed Tracing with OpenTelemetry + Jaeger
**Technical Approach:** Instrument all bridges, Memory Service, LIFELINE Supervisor, and Control Centre with OpenTelemetry Python SDK. Propagate `traceparent` headers through A2A calls. Export to Jaeger collector. Add span attributes: `agent.id`, `operation`, `memory.record_id`, `lifeline.stage`. Create service map dashboard.
**Files:** `otel-instrumentation.py`, `jaeger-config.yml`, `grafana/dashboards/tracing.json`
**Effort:** 3 days | **Priority:** P1

### 1.6 Metrics Collection with Prometheus + Node Exporter
**Technical Approach:** Expose `/metrics` on all services (Prometheus client). Key metrics: `bridge_requests_total{agent,status}`, `bridge_latency_seconds{agent}`, `memory_records_total{type,status}`, `lifeline_tasks_queued{agent}`, `lifeline_provider_health{provider}`, `control_centre_active_sessions`. Deploy Prometheus with service discovery. Add alerting rules for: bridge down > 1min, memory service latency > 5s, LIFELINE degraded mode active, provider rate-limit > 80%.
**Files:** `prometheus.yml`, `alert-rules.yml`, `grafana/dashboards/overview.json`
**Effort:** 2 days | **Priority:** P0

### 1.7 Zero-Downtime Deployment Pipeline (GitOps with ArgoCD/Flux)
**Technical Approach:** Store all Kubernetes/Podman manifests in Git repo. Use ArgoCD (or Flux for lighter weight) for declarative deployment. Implement blue-green for bridges, rolling for stateless services. Add pre-deployment checks: contract tests, migration dry-run, health verification. Rollback on metric regression.
**Files:** `argocd/applications/*.yaml`, `k8s/base/*`, `k8s/overlays/prod/*`, `.github/workflows/deploy.yml`
**Effort:** 4 days | **Priority:** P2

### 1.8 Shared Workspace as Persistent Volume with Snapshots
**Technical Approach:** Move `/root/ai-workspace` to a dedicated persistent volume (Longhorn, Rook-Ceph, or hostPath with scheduled snapshots). Implement snapshot policy: hourly for 24h, daily for 30d, weekly for 1yr. Add `arthurcorp-snapshot` CLI for manual snapshots before risky operations.
**Files:** `pvc-workspace.yaml`, `snapshot-policy.yaml`, `scripts/arthurcorp-snapshot.sh`
**Effort:** 1 day | **Priority:** P1

---

## CATEGORY 2: AGENT CAPABILITY ENHANCEMENTS (7 items)

### 2.1 Agent Capability Registry & Dynamic Discovery
**Technical Approach:** Extend A2A agent cards with `capabilities` array (structured: `{"name":"code_generation","languages":["python","rust"],"max_context":128000}`). Build registry service (`/api/v1/agents/capabilities`) that aggregates from all bridges. Hermes queries registry before delegation to match task requirements to agent capabilities.
**Files:** `agent-registry.py`, bridge updates (add capability field), `hermes/delegation_engine.py`
**Effort:** 3 days | **Priority:** P0

### 2.2 Agent Pool Auto-Scaling (Horizontal Pod Autoscaler for Bridges)
**Technical Approach:** Run multiple bridge replicas per agent type behind load balancer. HPA scales on `bridge_request_queue_depth` and `bridge_latency_p99`. Bridges register with registry on startup, deregister on shutdown. Session affinity via `contextId` sticky routing.
**Files:** `hpa-bridges.yaml`, `bridge-leader-election.py`, `session-affinity-middleware.py`
**Effort:** 4 days | **Priority:** P1

### 2.3 Unified Agent SDK (Python/TypeScript) for Bridge Development
**Technical Approach:** Extract common bridge logic into `arthurcorp-agent-sdk` package: base HTTP server, A2A protocol handling, memory service client, LIFELINE client, structured logging, metrics, tracing. New bridges inherit from `BaseAgentBridge`. Publish to internal PyPI/npm.
**Files:** `arthurcorp-agent-sdk/`, `pyproject.toml`, `package.json`, bridge refactors
**Effort:** 5 days | **Priority:** P1

### 2.4 Agent Sandboxing with gVisor/Kata Containers
**Technical Approach:** Run each bridge in gVisor (runsc) or Kata Containers for syscall isolation. Prevent agent code execution from escaping to host. Configure seccomp profiles per agent type (OpenCode: wider; Pi: restrictive). Add `--security-opt` to docker-compose.
**Files:** `runtime-class.yaml`, `seccomp-profiles/*.json`, `docker-compose.yml` updates
**Effort:** 3 days | **Priority:** P2

### 2.5 Agent Version Management & Canary Deployments
**Technical Approach:** Tag bridge images with semantic version (`arthurcorp/opencode-bridge:v1.2.3`). Deploy canary (10% traffic) via Traefik weighted routing. Automated canary analysis: compare error rate, latency, memory update success rate against baseline. Promote or rollback via ArgoCD.
**Files:** `canary-analysis.py`, `argo-rollouts.yaml`, `.github/workflows/canary.yml`
**Effort:** 3 days | **Priority:** P2

### 2.6 Specialised Agent Modes (Planner, Reviewer, Coder, Tester Personas)
**Technical Approach:** Add `mode` parameter to A2A requests. Each bridge supports personas via system prompt injection: `planner` (architectural decomposition), `reviewer` (security/quality focus), `coder` (implementation), `tester` (test generation). Hermes selects mode per subtask.
**Files:** Bridge updates (`mode` handling), `hermes/persona_prompts/`, `agent-capabilities.md`
**Effort:** 2 days | **Priority:** P1

### 2.7 Agent-to-Agent Direct Messaging (Pub/Sub via NATS/Redis Streams)
**Technical Approach:** Deploy NATS JetStream for agent-to-agent async messaging. Bridges subscribe to `agents.{agent_id}.commands` and publish to `agents.{agent_id}.events`. Enables: progress streaming, handoff notifications, collaborative editing, long-running task coordination without Hermes polling.
**Files:** `nats-config.conf`, `bridge-nats-client.py`, `hermes/nats-coordinator.py`
**Effort:** 3 days | **Priority:** P1

---

## CATEGORY 3: MEMORY & KNOWLEDGE SYSTEMS (9 items)

### 3.1 Memory Service: Vector Embeddings & Semantic Search (pgvector/FAISS)
**Technical Approach:** Add `embedding` column (BLOB) to `memory_records`. On record create/update, generate embedding via local sentence-transformers model (all-MiniLM-L6-v2) or NVIDIA embedding API. Implement `/api/v1/memory/semantic-search` with cosine similarity. Add hybrid search (BM25 + vector) with reciprocal rank fusion.
**Files:** `memory_service/embeddings.py`, `memory_service/search_hybrid.py`, `migrations/002_embeddings.sql`
**Effort:** 4 days | **Priority:** P0

### 3.2 Memory Service: Graph Relationships (Neo4j/SQLite Graph Extension)
**Technical Approach:** Add `memory_relationships` table: `source_id`, `target_id`, `relationship_type` (references, supersedes, derived_from, contradicts, implements). Implement `/api/v1/memory/records/{id}/graph` returning subgraph. Visualise in Control Centre as interactive force-directed graph.
**Files:** `migrations/003_relationships.sql`, `memory_service/graph.py`, `memory_dashboard.html` (graph view)
**Effort:** 3 days | **Priority:** P1

### 3.3 Memory Service: Temporal Versioning & Time-Travel Queries
**Technical Approach:** Current `versions` table stores snapshots. Add `valid_from`/`valid_to` timestamps for bitemporal model. Implement `AS OF TIMESTAMP` query syntax via view. Enable: "Show memory state as of 2026-12-15", "What did agent believe on date X?".
**Files:** `migrations/004_temporal.sql`, `memory_service/temporal.py`, API extensions
**Effort:** 2 days | **Priority:** P1

### 3.4 Memory Service: Policy-Based Auto-Approval Engine
**Technical Approach:** Implement `approval_policies` table: `policy_id`, `record_type`, `agent_id`, `confidence_threshold`, `auto_approve` (bool), `requires_human` (bool). On record create, evaluate policies. If `auto_approve` and confidence ≥ threshold → set `approval_status=approved`. Hermes reviews only `requires_human=true` or conflicts.
**Files:** `migrations/005_policies.sql`, `memory_service/approval_engine.py`, `approval_dashboard.html` (policy management UI)
**Effort:** 3 days | **Priority:** P0

### 3.5 Memory Service: Cross-Project Memory Isolation & Sharing
**Technical Approach:** Enforce `project_id` namespace. Add `project_acl` table: `project_id`, `agent_id`, `permission` (read/write/admin). Implement `/api/v1/projects/{id}/share` for controlled sharing. Default: agents see only own project + org memory. Hermes can grant cross-project access.
**Files:** `migrations/006_acl.sql`, `memory_service/acl.py`, API extensions
**Effort:** 2 days | **Priority:** P1

### 3.6 Knowledge Base: Automated Document Ingestion Pipeline
**Technical Approach:** Build `knowledge-ingestor` service: watches `/root/ai-workspace/knowledge-operations/` for changes. Parses Markdown, extracts front-matter, chunks by headers, generates embeddings, stores in Memory Service as `record_type=knowledge_chunk` with `project_id=knowledge-base`. Runs on schedule + webhook trigger.
**Files:** `knowledge-ingestor.py`, `systemd/knowledge-ingestor.service`, `knowledge-operations/INGESTION_RULES.md`
**Effort:** 3 days | **Priority:** P1

### 3.7 Knowledge Base: RAG-Augmented Agent Context Loading
**Technical Approach:** Modify bridge `load_memory_files()` to: 1) Load org/project/agent memory (current), 2) Query Memory Service semantic search for task-relevant knowledge chunks (top-k=5), 3) Prepend as "Relevant Knowledge" section. Cache embeddings for 5min to avoid re-embedding.
**Files:** Bridge updates (`rag_context.py`), `memory_service/rag_client.py`
**Effort:** 2 days | **Priority:** P0

### 3.8 Knowledge Base: Automated Fact Extraction & Verification
**Technical Approach:** Scheduled job scans `knowledge_chunk` records. Uses LLM (DeepSeek Harness) to extract structured facts: `{subject, predicate, object, confidence, source_record_id}`. Stores in `extracted_facts` table. Cross-references multiple sources; flags contradictions. Verification pipeline: human review for `confidence < 0.8`.
**Files:** `fact-extractor.py`, `migrations/007_facts.sql`, `verification_workflow.py`
**Effort:** 4 days | **Priority:** P2

### 3.9 Knowledge Base: Continuous Audit & Drift Detection
**Technical Approach:** `arthurcorp-memory-audit` extended with: schema drift detection (compare DB schema to migration files), content staleness (records not updated > 90 days), orphan records (no project/agent reference), duplicate detection (simhash > 0.95), broken references (missing `project_id`/`agent_id`). Runs daily via cron; posts to Control Centre.
**Files:** `arthurcorp-memory-audit` (extend), `audit-rules/`, `grafana/dashboards/audit.json`
**Effort:** 2 days | **Priority:** P1

---

## CATEGORY 4: OBSERVABILITY & MONITORING (6 items)

### 4.1 Unified Observability Stack (Grafana + Prometheus + Loki + Tempo + Pyroscope)
**Technical Approach:** Deploy Grafana as single pane of glass. Data sources: Prometheus (metrics), Loki (logs), Tempo (traces), Pyroscope (profiles). Pre-built dashboards: Workshop Overview, Agent Health, Memory Service, LIFELINE, Control Centre. Alerting via Alertmanager → webhook → Control Centre notifications.
**Files:** `docker-compose.observability.yml`, `grafana/provisioning/datasources/*.yaml`, `grafana/provisioning/dashboards/*.yaml`
**Effort:** 2 days | **Priority:** P0

### 4.2 Real-Time Agent Health Dashboard with WebSocket Updates
**Technical Approach:** Control Centre `/api/status` → WebSocket `/ws/agents`. Bridges push health heartbeats every 10s. Frontend: live status badges, latency sparklines, request rate charts, error rate alerts. Auto-refresh on agent register/deregister.
**Files:** `health-monitor/ws_handler.py`, `health-monitor/static/agent-health.js`, `index.html` (WebSocket integration)
**Effort:** 2 days | **Priority:** P1

### 4.3 Distributed Request Tracing with Correlation IDs
**Technical Approach:** All external requests get `X-Request-ID` (UUID). Bridges propagate as `traceparent` header. Memory Service, LIFELINE, Control Centre read/inject. Jaeger UI shows end-to-end flow: Hermes → Bridge → Memory Service → LIFELINE → Provider. Add `trace_id` to all log entries.
**Files:** `otel-middleware.py`, bridge updates, `jaeger-query` integration
**Effort:** 2 days | **Priority:** P1

### 4.4 Automated Incident Response Runbooks
**Technical Approach:** Define runbooks as YAML: `incident_type`, `detection_query` (PromQL), `diagnosis_steps`, `remediation_actions` (scripts), `escalation`. Engine evaluates detection queries every 30s. On match: creates incident record, runs diagnosis, executes remediation if `auto_remediate=true`, notifies Hermes/Arthur.
**Files:** `runbooks/*.yaml`, `incident-engine.py`, `remediation-scripts/`
**Effort:** 3 days | **Priority:** P1

### 4.5 SLO/SLI Definitions & Error Budget Tracking
**Technical Approach:** Define SLIs per service: Bridge Availability (99.9%), Bridge Latency P99 (<5s), Memory Service Write Latency P99 (<1s), LIFELINE Recovery Time (<30s). Implement error budget burn rate alerts (1x, 2x, 5x). Weekly SLO report in Control Centre.
**Files:** `slo-definitions.yaml`, `error-budget-tracker.py`, `grafana/dashboards/slo.json`
**Effort:** 2 days | **Priority:** P1

### 4.6 Continuous Profiling for Performance Regression Detection
**Technical Approach:** Integrate Pyroscope agent in all Python services. Profile CPU, memory, allocations. CI pipeline: on PR, run load test (locust), compare profiles against baseline. Flag regressions > 10% CPU or > 20% memory. Store flamegraphs in Control Centre.
**Files:** `pyroscope-config.py`, `.github/workflows/profile.yml`, `locust-load-test.py`
**Effort:** 2 days | **Priority:** P2

---

## CATEGORY 5: DEVELOPER EXPERIENCE & TOOLING (8 items)

### 5.1 ARTHURCORP CLI (`arthurcorp` command)
**Technical Approach:** Single Go/Python CLI bundling all operations: `arthurcorp agent list`, `arthurcorp agent logs opencode`, `arthurcorp memory search "query"`, `arthurcorp lifeline status`, `arthurcorp deploy --canary`, `arthurcorp snapshot create`, `arthurcorp audit run`. Config via `~/.arthurcorp/config.yaml`. Tab completion for bash/zsh/fish.
**Files:** `arthurcorp-cli/`, `pyproject.toml` / `go.mod`, `completions/`
**Effort:** 4 days | **Priority:** P0

### 5.2 Developer Portal (Web UI for Agent Management)
**Technical Approach:** Extend Control Centre (port 4110) with React/HTMX frontend. Pages: Agent Registry (capabilities, health, logs), Memory Explorer (search, graph, versions), LIFELINE Control (queue, providers, incidents), Deployment Hub (versions, canary, rollback), Audit Log. Auth: OIDC (Keycloak) or simple token.
**Files:** `control-centre/frontend/`, `control-centre/api/`, `control-centre/auth/`
**Effort:** 6 days | **Priority:** P0

### 5.3 Local Development Environment (DevContainer / Tilt / Skaffold)
**Technical Approach:** `.devcontainer/devcontainer.json` with all services pre-built. `Tiltfile` for live reload: edit bridge code → auto-restart bridge pod → test. `skaffold.yaml` for sync to remote cluster. VS Code tasks for common operations.
**Files:** `.devcontainer/`, `Tiltfile`, `skaffold.yaml`, `.vscode/tasks.json`
**Effort:** 3 days | **Priority:** P1

### 5.4 Automated Contract Testing for A2A Bridges
**Technical Approach:** Define A2A contract tests (Pact/Schemathesis): agent card schema, message/send request/response, error formats, memory update blocks. Run in CI on every bridge change. Publish contract to registry. Consumer-driven contracts: Hermes tests against bridge contracts.
**Files:** `contracts/a2a-pact.yaml`, `tests/contract/`, `.github/workflows/contract-test.yml`
**Effort:** 3 days | **Priority:** P1

### 5.5 Interactive API Documentation (OpenAPI/Swagger + Scalar/Redoc)
**Technical Approach:** Generate OpenAPI 3.1 specs from code (FastAPI-style decorators or manual). Serve at `/docs` on each service. Scalar UI for interactive testing. Include auth examples, memory update block format, LIFELINE error codes.
**Files:** `openapi/*.yaml`, `docs/scalar.html`, bridge decorators
**Effort:** 2 days | **Priority:** P1

### 5.6 Integration Test Suite (End-to-End Workshop Scenarios)
**Technical Approach:** Playwright/Pytest suite: `test_full_delegation_flow`, `test_memory_capture_retrieval`, `test_lifeline_failover`, `test_canary_deployment`, `test_multi_agent_collaboration`. Run nightly. Report to Control Centre. Flaky test detection.
**Files:** `tests/e2e/`, `conftest.py`, `.github/workflows/e2e.yml`
**Effort:** 4 days | **Priority:** P0

### 5.7 Debug/Replay Mode for Agent Sessions
**Technical Approach:** Record all A2A requests/responses (with memory updates) to `session_recordings/{context_id}.jsonl`. CLI: `arthurcorp session replay <context_id> --step` for step-through debugging. Redaction for secrets. Export as Markdown for post-mortems.
**Files:** `session-recorder.py`, `arthurcorp-cli/session_replay.py`, `bridge-middleware/recording.py`
**Effort:** 3 days | **Priority:** P1

### 5.8 Agent Performance Benchmarking Harness
**Technical Approach:** Standardised benchmarks per agent type: code generation (HumanEval subset), refactoring (Defects4J), reasoning (GPQA), debugging (QuixBugs). Run weekly. Track latency, token usage, success rate, quality score (LLM-as-judge). Trend dashboard in Control Centre.
**Files:** `benchmarks/`, `benchmark-runner.py`, `grafana/dashboards/benchmarks.json`
**Effort:** 3 days | **Priority:** P2

---

## CATEGORY 6: SECURITY & RESILIENCE (5 items)

### 6.1 Secrets Management (HashiCorp Vault / SOPS / Sealed Secrets)
**Technical Approach:** Migrate all API keys (NVIDIA, future providers) from `models.json` to Vault. Bridges read secrets at startup via Vault Agent injector. Rotate keys monthly via CI. Audit trail for all secret access. Fallback to SOPS-encrypted files for air-gapped environments.
**Files:** `vault-policies.hcl`, `vault-agent-config.hcl`, `secrets/*.sops.yaml`, bridge updates
**Effort:** 3 days | **Priority:** P0

### 6.2 mTLS Between All Services (SPIFFE/SPIRE or cert-manager)
**Technical Approach:** Deploy SPIRE for workload identity. All service-to-service comms (Bridge ↔ Memory Service, Bridge ↔ LIFELINE, Control Centre ↔ all) use mTLS. Certificates auto-rotated every 24h. Verify via `openssl s_client`.
**Files:** `spire-config.yaml`, `cert-manager-issuers.yaml`, service mesh config
**Effort:** 3 days | **Priority:** P1

### 6.3 Authentication & Authorisation (OIDC + RBAC)
**Technical Approach:** Keycloak realm for ARTHURCORP. Roles: `arthur` (admin), `hermes` (orchestrator), `agent-bridge` (service), `developer` (read/write), `auditor` (read). All APIs validate JWT. Control Centre SSO. Audit log for all privileged actions.
**Files:** `keycloak-realm.json`, `auth-middleware.py`, `rbac-policies.yaml`
**Effort:** 3 days | **Priority:** P1

### 6.4 Supply Chain Security (SBOM + Sigstore + Dependency Scanning)
**Technical Approach:** Generate SBOM (Syft) for every container image. Sign with Cosign (keyless). Verify on deploy. Trivy scan in CI for CVEs > MEDIUM. Renovate bot for dependency updates. Pin base images to digest.
**Files:** `.github/workflows/supply-chain.yml`, `cosign.pub`, `renovate.json`
**Effort:** 2 days | **Priority:** P1

### 6.5 Disaster Recovery & Backup Automation
**Technical Approach:** Automated backup: Memory Service DB (daily + WAL continuous), LIFELINE DB (daily), Knowledge Base (daily), Workspace (hourly snapshots). Store in encrypted S3-compatible (MinIO). Quarterly DR drill: restore to staging, run integration tests, verify RPO < 1h, RTO < 4h. Document runbook.
**Files:** `backup-cronjob.yaml`, `restore-procedure.md`, `dr-drill-checklist.md`, `minio-bucket-policy.json`
**Effort:** 2 days | **Priority:** P0

---

## CATEGORY 7: BRAND NEW UI/DASHBOARD — ARTHURCORP CONTROL CENTRE v2 (4 items)

### 7.1 Unified Control Centre Dashboard (Single-Page Application)
**Technical Approach:** React 18 + TypeScript + Vite + Tailwind CSS. Layout: Left nav (Dashboard, Agents, Memory, LIFELINE, Deployments, Audit, Settings). Top bar: org switcher, user menu, global search (cmd+k), notifications bell. Real-time via WebSocket. Responsive (mobile for on-call).
**Files:** `control-centre-v2/frontend/`, `package.json`, `tailwind.config.js`, `vite.config.ts`
**Effort:** 5 days | **Priority:** P0

### 7.2 Agent Management Workbench
**Technical Approach:** Page with: Agent Grid (cards: status, latency, queue depth, last task), Capability Matrix (table: agent × capability), Log Viewer (filter by agent, level, time, trace_id), Config Editor (YAML with validation), Deploy Action (version selector, canary toggle, rollback button). Uses `/api/v1/agents/*` endpoints.
**Files:** `control-centre-v2/frontend/src/pages/Agents/`, `control-centre-v2/api/agents.py`
**Effort:** 4 days | **Priority:** P0

### 7.3 Memory & Knowledge Explorer
**Technical Approach:** Page with: Semantic Search Bar (vector + keyword), Results List (snippet, relevance, project, agent, type), Graph Visualisation (Cytoscape.js: nodes=records, edges=relationships), Version Timeline (slider for time-travel), Policy Manager (CRUD for auto-approval policies), Fact Browser (extracted facts with verification status).
**Files:** `control-centre-v2/frontend/src/pages/Memory/`, `control-centre-v2/api/memory.py`
**Effort:** 4 days | **Priority:** P0

### 7.4 LIFELINE Resilience Command Centre
**Technical Approach:** Page with: Provider Health Grid (status, rate-limit %, latency, circuit breaker state), Task Queue (filter by agent, status, priority; actions: retry, reassign, cancel), Incident Timeline (chronological, severity colour, runbook link), Degraded Mode Banner (global, dismissible), Fallback Decision Log (table: task, primary→fallback, reason, authorised_by), Recovery Metrics (MTTR, success rate, provider availability).
**Files:** `control-centre-v2/frontend/src/pages/Lifeline/`, `control-centre-v2/api/lifeline.py`
**Effort:** 3 days | **Priority:** P0

---

## PRIORITISATION MATRIX

| ID | Item | Effort | Priority | Dependencies |
|----|------|--------|----------|--------------|
| 1.1 | Containerise All Services | 3d | P0 | — |
| 1.2 | Service Mesh (Traefik) | 2d | P0 | 1.1 |
| 1.6 | Prometheus Metrics | 2d | P0 | 1.1 |
| 1.8 | Workspace Snapshots | 1d | P1 | 1.1 |
| 2.1 | Agent Capability Registry | 3d | P0 | — |
| 2.3 | Unified Agent SDK | 5d | P1 | 2.1 |
| 2.6 | Specialised Agent Modes | 2d | P1 | 2.1 |
| 2.7 | Agent-to-Agent Pub/Sub | 3d | P1 | 1.2 |
| 3.1 | Vector Embeddings Search | 4d | P0 | Memory Service |
| 3.4 | Auto-Approval Engine | 3d | P0 | Memory Service |
| 3.7 | RAG Context Loading | 2d | P0 | 3.1 |
| 3.9 | Continuous Audit | 2d | P1 | Memory Service |
| 4.1 | Unified Observability | 2d | P0 | 1.1, 1.6 |
| 4.2 | Real-Time Health WS | 2d | P1 | 4.1 |
| 5.1 | ARTHURCORP CLI | 4d | P0 | — |
| 5.2 | Developer Portal | 6d | P0 | 4.1, 7.1 |
| 5.6 | E2E Test Suite | 4d | P0 | 5.1 |
| 6.1 | Secrets Management | 3d | P0 | — |
| 6.5 | Disaster Recovery | 2d | P0 | 1.8 |
| 7.1 | Control Centre v2 SPA | 5d | P0 | 4.1 |
| 7.2 | Agent Workbench | 4d | P0 | 7.1 |
| 7.3 | Memory Explorer | 4d | P0 | 7.1, 3.1, 3.2 |
| 7.4 | LIFELINE Command Centre | 3d | P0 | 7.1 |

**Total Estimated Effort:** ~95 developer-days (≈ 19 weeks for 1 dev, ≈ 5 weeks for 4 devs)

---

## IMPLEMENTATION PHASING

### Phase 1: Foundation (Weeks 1–4) — P0 Only
- 1.1, 1.2, 1.6, 1.8 — Containerisation, Service Mesh, Metrics, Snapshots
- 2.1, 2.6 — Capability Registry, Agent Modes
- 3.1, 3.4, 3.7 — Vector Search, Auto-Approval, RAG Context
- 4.1 — Observability Stack
- 5.1 — ARTHURCORP CLI
- 6.1, 6.5 — Secrets, DR
- 7.1 — Control Centre v2 Core

### Phase 2: Integration & Automation (Weeks 5–8)
- 1.3, 1.4, 1.5 — Config, Logging, Tracing
- 2.3, 2.7 — SDK, Pub/Sub
- 3.2, 3.5, 3.9 — Graph, ACL, Audit
- 4.2, 4.3, 4.4 — Real-time, Tracing, Incident Response
- 5.2, 5.3, 5.4, 5.6 — Portal, DevEnv, Contract Tests, E2E
- 6.2, 6.3, 6.4 — mTLS, Auth, Supply Chain
- 7.2, 7.3, 7.4 — Workbench, Memory Explorer, LIFELINE Centre

### Phase 3: Advanced & Polish (Weeks 9–12)
- 1.7 — GitOps Deployment
- 2.2, 2.4, 2.5 — Auto-scaling, Sandboxing, Canary
- 3.3, 3.6, 3.8 — Temporal, Ingestion, Fact Extraction
- 4.5, 4.6 — SLOs, Profiling
- 5.5, 5.7, 5.8 — API Docs, Replay, Benchmarks

---

## SUCCESS CRITERIA

| Metric | Target |
|--------|--------|
| Workshop startup time (cold) | < 60s |
| Agent bridge deployment (rolling) | Zero downtime |
| Memory service write latency (P99) | < 500ms |
| Semantic search latency (P99) | < 1s |
| LIFELINE failover time | < 10s |
| Control Centre page load | < 2s |
| E2E test suite pass rate | 100% |
| Secret rotation frequency | Monthly, automated |
| DR drill RPO / RTO | < 1h / < 4h |
| Developer onboarding time | < 30 min (devcontainer) |

---

## APPENDIX: QUICK REFERENCE — CURRENT SERVICE PORTS

| Service | Port | Protocol | Status |
|---------|------|----------|--------|
| OpenCode Server | 4096 | HTTP | Internal |
| OpenCode A2A | 4100 | A2A/JSON-RPC | ✅ Active |
| Aider A2A | 4101 | A2A/JSON-RPC | ✅ Active |
| Pi A2A | 4102 | A2A/JSON-RPC | ✅ Active |
| DeepSeek Harness A2A | 4103 | A2A/JSON-RPC | ✅ Active |
| LIFELINE Supervisor | 4104 | REST | ✅ Active |
| Memory Service | 4105 | REST | ✅ Active |
| Cline A2A | 4106 | A2A/JSON-RPC | ✅ Active |
| Control Centre | 4110 | HTTP/WS | ✅ Active |
| **Future: Traefik** | **80/443** | **HTTP/HTTPS** | **Planned** |
| **Future: Prometheus** | **9090** | **HTTP** | **Planned** |
| **Future: Grafana** | **3000** | **HTTP** | **Planned** |
| **Future: Jaeger** | **16686** | **HTTP** | **Planned** |

---

*End of Overhaul Plan*