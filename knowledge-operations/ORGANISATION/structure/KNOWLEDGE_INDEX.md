# KNOWLEDGE INDEX — Searchable Index

## How to Use This Index

Search by any of the following dimensions:
- **Topic** — Technical subject matter
- **Project** — PROJECT LIFELINE, PROJECT KNOWLEDGE, PROJECT ZERO
- **Agent** — Hermes, OpenCode, Aider, Pi, DeepSeek Harness
- **Component** — Bridges, supervisor, Control Centre, inference provider
- **Error message** — HTTP 429, HTTP 503, HTTP 401, ModuleNotFoundError
- **Decision** — Architectural decisions D1-D8
- **File path** — Any absolute path in the registry
- **Verification status** — VERIFIED, SOURCE_CONFIRMED, REPORTED, INFERRED, UNVERIFIED, SUPERSEDED

## Index by Topic

| Topic | Documents | Verification |
|-------|-----------|--------------|
| Inference provider (NVIDIA) | DOC-001 (models.json), DOC-002 (config.yaml), LIFELINE baseline | SOURCE_CONFIRMED |
| Shared API key | BASELINE_REPORT (LIFELINE), BASELINE_REPORT (KNOWLEDGE) | SOURCE_CONFIRMED |
| A2A bridges (4100-4103) | LIFELINE baseline, current-a2a-integrations.md | SOURCE_CONFIRMED |
| Circuit breaker | LIFELINE rate_limit_detector.py, circuit_breaker.py | VERIFIED |
| Retry scheduling | LIFELINE retry_scheduler.py | VERIFIED |
| Circuit breaker states | LIFELINE circuit_breaker.py | VERIFIED |
| Provider recovery detection | LIFELINE recovery_detector.py | VERIFIED |
| Task persistence | LIFELINE safe_recovery.py, supervisor.py | VERIFIED |
| Task idempotency | LIFELINE safe_recovery.py | VERIFIED |
| Stale task detection | LIFELINE safe_recovery.py | VERIFIED |
| Fallback routing | LIFELINE fallback_router.py | VERIFIED |
| Provider registry | LIFELINE provider_registry.py | VERIFIED |
| Capability matching | LIFELINE capability_matcher.py | VERIFIED |
| Cost controls | LIFELINE cost_control.py | VERIFIED |
| Fallback reporting | LIFELINE fallback_reporting.py | VERIFIED |
| Control Centre | health-monitor/app.py, index.html | VERIFIED |
| LIFELINE dashboard | health-monitor/lifeline_dashboard.html | VERIFIED |
| Degraded mode | LIFELINE supervisor.py | VERIFIED |
| Bridge fixes (429 → structured error) | opencode-a2a-bridge.py, aider-a2a-bridge.py, pi-a2a-bridge.py, deepseek-a2a-bridge.py | VERIFIED |
| Agent startup knowledge loading | .hermes.md, .hermes/memories/MEMORY.md | SOURCE_CONFIRMED |
| Four-layer memory | PROJECT MEMORY.md, .hermes/memories/MEMORY.md | SOURCE_CONFIRMED |
|| Decisions D1-D8 | .hermes/memories/MEMORY.md Section 11 | SOURCE_CONFIRMED ||
|| PROJECT DUSKLIGHT — Adreno GPU fix | `docs/PROJECT_BRIEF.md`, `docs/ADRENO_ANALYSIS.md`, `fixes/ADRENO_FIX.md` | SOURCE_CONFIRMED ||
|| WGSL storage texture fix | `mods/ao_mod/res/gtao.wgsl`, `preprocess_depth.wgsl`, `denoise.wgsl` | SOURCE_CONFIRMED ||
|| WebGPU error callback | `src/dusk/mods/svc/gfx.cpp` — `gfx_setup_error_callback()` | SOURCE_CONFIRMED ||
|| Surface format selection | `src/dusk/mods/svc/gfx.cpp` — `preferred_formats[]` | SOURCE_CONFIRMED ||

## Index by Project

### PROJECT LIFELINE
- Base: `/root/ai-workspace/project-lifeline/`
- Baseline: `BASELINE_REPORT.md`
- API Contract: `API_CONTRACT.md`
- Supervisor: `supervisor.py` (port 4104)
- Components: `rate_limit_detector.py`, `circuit_breaker.py`, `retry_scheduler.py`, `recovery_detector.py`, `safe_recovery.py`, `provider_registry.py`, `capability_matcher.py`, `cost_control.py`, `fallback_router.py`, `fallback_reporting.py`
- Integrations: `opencode_lifeline_integration.py`, `aider_lifeline_integration.py`, `pi_lifeline_integration.py`
- Scripts: `start-supervisor.sh`, `stop-supervisor.sh`, `delegate_stage2.py`, `delegate_stage4.py`, `delegate_stages57.py`
- Tests: `e2e_test_report.md`, `regression_test_report.md`
- Reviews: `architecture_review.md`, `failure_mode_analysis.md`, `security_review.md`, `integration_review.md`

### PROJECT KNOWLEDGE
- Base: `/root/ai-workspace/knowledge-operations/`
- Baseline: `BASELINE_REPORT.md`
- Profile: `ORGANISATION_PROFILE.md`
- Policies: `KNOWLEDGE_POLICIES.md`
- Registry: `DOCUMENT_REGISTRY.md`
- Index: `KNOWLEDGE_INDEX.md`
- Architecture: `SYSTEM_ARCHITECTURE.md`

### PROJECT ZERO
- Gap analysis: `PROJECT_ZERO_GAP_ANALYSIS.md`
- Decisions: D1-D8 (in PROJECT_MEMORY.md and .hermes/memories/MEMORY.md)
- Documentation: `/root/ai-workspace/docs/` (current-a2a-integrations.md, d2-bridge-migration-analysis.md)

### PROJECT DUSKLIGHT
- Base: `knowledge-operations/PROJECTS/Project Dusklight/`
- Source: `extracted/dusklight-2.0.3/`
- Docs: `docs/PROJECT_BRIEF.md`, `docs/ADRENO_ANALYSIS.md`, `fixes/ADRENO_FIX.md`
- WGSL shaders: `mods/ao_mod/res/gtao.wgsl`, `preprocess_depth.wgsl`, `denoise.wgsl`
- C++ service: `src/dusk/mods/svc/gfx.cpp`
- Screenshots: `Screenshot_20261105_195421_Dusklight.jpg`, `Screenshot_20261105_212753_Dusklight.jpg`

## Index by Agent

### Hermes
- Memory: `/root/.hermes/memories/MEMORY.md`, `/root/.hermes/memories/USER.md`
- Identity: `/root/.hermes/SOUL.md`
- Context: `/root/ai-workspace/.hermes.md`
- Individual: `/root/ai-workspace/memory/agent-hermes.md`
- Role: Chief PM & Orchestrator
- Endpoint: Native

### OpenCode
- Individual: `/root/ai-workspace/memory/agent-opencode.md`
- Bridge: port 4100 (`opencode-a2a-bridge.py`)
- Server: port 4096 (`opencode serve`)
- Role: Primary Software Developer

### Aider
- Individual: `/root/ai-workspace/memory/agent-aider.md`
- Bridge: port 4101 (`aider-a2a-bridge.py`)
- Config: `/data/data/ai.antigem/files/home/.aider/`
- Role: Code Editing & Git

### Pi
- Individual: `/root/ai-workspace/memory/agent-pi.md`
- Bridge: port 4102 (`pi-a2a-bridge.py`)
- CLI: `/data/data/ai.antigem/files/usr/bin/pi`
- Role: Lightweight Coding & Technical

### DeepSeek Harness
- Individual: `/root/ai-workspace/memory/agent-deepseek-harness.md`
- Bridge: port 4103 (`deepseek-a2a-bridge.py`)
- DSH: `/data/data/ai.antigem/files/home/.dsh/`
- Role: Reasoning & Specialist Development

## Index by Component

| Component | Files | Status |
|-----------|-------|--------|
| Supervisor daemon | `supervisor.py`, `start-supervisor.sh`, `stop-supervisor.sh` | Active |
| Rate-limit detector | `rate_limit_detector.py` | Active |
| Circuit breaker | `circuit_breaker.py` | Active |
| Retry scheduler | `retry_scheduler.py` | Active |
| Recovery detector | `recovery_detector.py` | Active |
| Safe recovery | `safe_recovery.py` | Active |
| Provider registry | `provider_registry.py` | Active |
| Capability matcher | `capability_matcher.py` | Active |
| Cost controller | `cost_control.py` | Active |
| Fallback router | `fallback_router.py` | Active |
| Fallback reporter | `fallback_reporting.py` | Active |
| OpenCode bridge | `opencode-a2a-bridge.py` | Active (structured error on 429) |
| Aider bridge | `aider-a2a-bridge.py` | Active (structured error on 429) |
| Pi bridge | `pi-a2a-bridge.py` | Active (structured error on 429) |
| DeepSeek bridge | `deepseek-a2a-bridge.py` | Active (structured error on 429) |
| Control Centre backend | `health-monitor/app.py` | Active (port 4110) |
| Control Centre frontend | `health-monitor/index.html` | Active (port 4110) |

## Index by Error Message

| Error | Occurs In | Handling |
|-------|-----------|----------|
| HTTP 429 Too Many Requests | All bridges → NVIDIA | Structured JSON-RPC error -32001, circuit breaker, cooldown |
| HTTP 503 Service Unavailable | All bridges → NVIDIA | Structured JSON-RPC error -32001, circuit breaker, cooldown |
| HTTP 401 Unauthorized | OpenCode bridge (server down) | Structured JSON-RPC error -32001 |
| HTTP 403 Forbidden | All bridges → NVIDIA | Structured JSON-RPC error -32001, quota_exhausted state |
| ModuleNotFoundError: No module named 'aider' | Aider bridge | Structured error, venv needs activation |
| No API key found for nvidia | Pi bridge | Structured error, key from models.json |
| NVIDIA_API_KEY not available | DeepSeek bridge | Structured error, key from models.json |

## Index by Decision

| Decision | Description | Status | Location |
|----------|-------------|--------|----------|
| D1 | Project memory writers — Agents via service; Hermes supervises | Approved | .hermes/memories/MEMORY.md §11 |
| D2 | Project memory loading — Bridges load 3 layers (org, project, agent) | Approved | .hermes/memories/MEMORY.md §11 |
| D3 | Session memory scope — Per A2A context_id | Approved | .hermes/memories/MEMORY.md §11 |
| D4 | Shared knowledge — Project memory + extracted decisions/facts | Approved | .hermes/memories/MEMORY.md §11 |
| D5 | Conflict resolution — Optimistic locking; Hermes resolves | Approved | .hermes/memories/MEMORY.md §11 |
| D6 | Control Centre protocol — REST API | Approved | .hermes/memories/MEMORY.md §11 |
| D7 | Memory daemon language — Python asyncio | Approved | .hermes/memories/MEMORY.md §11 |
| D8 | Initial event capture — Hermes-delegated tasks + MEMORY_UPDATE blocks | Approved | .hermes/memories/MEMORY.md §11 |

---

*End of KNOWLEDGE_INDEX.md*
