# DOCUMENT REGISTRY — ARTHURCORP

## Document Inventory

### Configuration Files
| Doc ID | Name | Path | Category | Owner | Project | Status | Sensitive | Last Modified |
|--------|------|------|----------|-------|---------|--------|-----------|---------------|
| CFG-001 | Hermes config.yaml | `/root/.hermes/config.yaml` | Configuration | Hermes | All | CURRENT | YES | 2026-12-15 |
| CFG-002 | Pi models.json | `/data/data/ai.antigem/files/home/.pi/agent/models.json` | Configuration | Pi / All | All | CURRENT | YES | 2026-12-14 |
| CFG-003 | Pi models-store.json | `/data/data/ai.antigem/files/home/.pi/agent/models-store.json` | Configuration | Pi | All | CURRENT | NO | 2026-12-14 |
| CFG-004 | Pi settings.json | `/data/data/ai.antigem/files/home/.pi/agent/settings.json` | Configuration | Pi | All | CURRENT | NO | 2026-12-14 |
| CFG-005 | Aider analytics.json | `/data/data/ai.antigem/files/home/.aider/analytics.json` | Configuration | Aider | All | CURRENT | NO | 2026-12-13 |
| CFG-006 | DeepSeek credentials.yaml | `/data/data/ai.antigem/files/home/.dsh/.credentials.yaml` | Configuration | DeepSeek | All | UNKNOWN | YES | 2026-12-13 |
| CFG-007 | OpenCode server password | `/root/ai-workspace/.opencode-server-password` | Configuration | OpenCode | All | UNKNOWN | YES | 2026-12-14 |
| CFG-008 | OpenCode bin | `/data/data/ai.antigem/files/home/.opencode/bin/` | Configuration | OpenCode | All | CURRENT | NO | 2026-12-13 |
| CFG-009 | Hermes .env | `/root/.hermes/.env` | Configuration | Hermes | All | UNKNOWN | YES | 2026-12-15 |

### Memory Files
| Doc ID | Name | Path | Category | Owner | Project | Status | Sensitive | Last Modified |
|--------|------|------|----------|-------|---------|--------|-----------|---------------|
| MEM-001 | Hermes MEMORY.md | `/root/.hermes/memories/MEMORY.md` | Memory | Hermes | All | CURRENT | NO | 2026-12-15 |
| MEM-002 | Hermes USER.md | `/root/.hermes/memories/USER.md` | Memory | Hermes | All | CURRENT | NO | 2026-12-15 |
| MEM-003 | Hermes SOUL.md | `/root/.hermes/SOUL.md` | Memory | Hermes | All | CURRENT | NO | 2026-12-13 |
| MEM-004 | Team memory | `/root/ai-workspace/ARTHURCORP_TEAM_MEMORY.md` | Memory | All | All | CURRENT | NO | 2026-12-14 |
| MEM-005 | Project memory | `/root/ai-workspace/PROJECT_MEMORY.md` | Memory | Hermes | All | CURRENT | NO | 2026-12-15 |
| MEM-006 | Gap analysis | `/root/ai-workspace/PROJECT_ZERO_GAP_ANALYSIS.md` | Memory | DeepSeek | PROJECT ZERO | HISTORICAL | NO | 2026-12-14 |
| MEM-007 | Agent Hermes memory | `/root/ai-workspace/memory/agent-hermes.md` | Memory | Hermes | All | CURRENT | NO | 2026-12-14 |
| MEM-008 | Agent OpenCode memory | `/root/ai-workspace/memory/agent-opencode.md` | Memory | OpenCode | All | CURRENT | NO | 2026-12-14 |
| MEM-009 | Agent Aider memory | `/root/ai-workspace/memory/agent-aider.md` | Memory | Aider | All | CURRENT | NO | 2026-12-14 |
| MEM-010 | Agent Pi memory | `/root/ai-workspace/memory/agent-pi.md` | Memory | Pi | All | CURRENT | NO | 2026-12-14 |
| MEM-011 | Agent DeepSeek memory | `/root/ai-workspace/memory/agent-deepseek-harness.md` | Memory | DeepSeek | All | CURRENT | NO | 2026-12-14 |
| MEM-012 | Agent Cline memory | `/root/ai-workspace/memory/agent-cline.md` | Memory | Cline | All | CURRENT | NO | 2026-12-15 |

### Project Documentation — PROJECT ZERO
|| Doc ID | Name | Path | Category | Owner | Project | Status | Sensitive | Last Modified |
||--------|------|------|----------|-------|---------|--------|-----------|---------------|
|| PZ-001 | PROJECT ZERO completion report | `knowledge-operations/PROJECTS/project-zero/implementation/completion_report.md` | Documentation | Hermes | PROJECT ZERO | CURRENT | NO | 2026-12-15 |
|| PZ-002 | Memory service API contract | `project-zero/API_CONTRACT.md` | Documentation | OpenCode | PROJECT ZERO | CURRENT | NO | 2026-12-14 |
|| PZ-003 | Memory service migration plan | `project-zero/MIGRATION_PLAN.md` | Documentation | OpenCode | PROJECT ZERO | CURRENT | NO | 2026-12-14 |
|| PZ-004 | Memory service daemon | `project-zero/memory_service/memory_service.py` | Implementation | OpenCode | PROJECT ZERO | CURRENT | NO | 2026-12-15 |
|| PZ-005 | Agent memory loader | `project-zero/memory_service/agent_memory_loader.py` | Implementation | Hermes | PROJECT ZERO | CURRENT | NO | 2026-12-15 |
|| PZ-006 | Audit command | `project-zero/arthurcorp-memory-audit` | Implementation | Hermes | PROJECT ZERO | CURRENT | NO | 2026-12-15 |
|| PZ-007 | Memory dashboard HTML | `health-monitor/memory_dashboard.html` | Implementation | Hermes | PROJECT ZERO | CURRENT | NO | 2026-12-15 |
|| PZ-008 | Approval dashboard HTML | `health-monitor/approval_dashboard.html` | Implementation | Hermes | PROJECT ZERO | CURRENT | NO | 2026-12-15 |

### Project Documentation — PROJECT DUSKLIGHT
|| Doc ID | Name | Path | Category | Owner | Project | Status | Sensitive | Last Modified |
||--------|------|------|----------|-------|---------|--------|-----------|---------------|
|| DUSK-001 | PROJECT DUSKLIGHT project brief | `knowledge-operations/PROJECTS/Project Dusklight/docs/PROJECT_BRIEF.md` | Documentation | Hermes | PROJECT DUSKLIGHT | CURRENT | NO | 2026-12-15 |
|| DUSK-002 | Adreno GPU architecture analysis | `knowledge-operations/PROJECTS/Project Dusklight/docs/ADRENO_ANALYSIS.md` | Documentation | Hermes | PROJECT DUSKLIGHT | CURRENT | NO | 2026-12-15 |
|| DUSK-003 | Adreno GPU fix documentation | `knowledge-operations/PROJECTS/Project Dusklight/fixes/ADRENO_FIX.md` | Documentation | Hermes | PROJECT DUSKLIGHT | CURRENT | NO | 2026-12-15 |
|| DUSK-004 | WGSL shader fix — gtao.wgsl | `project-zero/memory_service/../dusklight-2.0.3/mods/ao_mod/res/gtao.wgsl` | Implementation | Hermes | PROJECT DUSKLIGHT | CURRENT | NO | 2026-12-15 |
|| DUSK-005 | WGSL shader fix — preprocess_depth.wgsl | `knowledge-operations/PROJECTS/Project Dusklight/extracted/dusklight-2.0.3/mods/ao_mod/res/preprocess_depth.wgsl` | Implementation | Hermes | PROJECT DUSKLIGHT | CURRENT | NO | 2026-12-15 |
|| DUSK-006 | WGSL shader fix — denoise.wgsl | `knowledge-operations/PROJECTS/Project Dusklight/extracted/dusklight-2.0.3/mods/ao_mod/res/denoise.wgsl` | Implementation | Hermes | PROJECT DUSKLIGHT | CURRENT | NO | 2026-12-15 |
|| DUSK-007 | Gfx.cpp fixes — error callback, surface format | `knowledge-operations/PROJECTS/Project Dusklight/extracted/dusklight-2.0.3/src/dusk/mods/svc/gfx.cpp` | Implementation | Hermes | PROJECT DUSKLIGHT | CURRENT | NO | 2026-12-15 |
|| DUSK-008 | Screenshot — Dusklight issue #1 | `knowledge-operations/PROJECTS/Project Dusklight/Screenshot_20261105_195421_Dusklight.jpg` | Evidence | Hermes | PROJECT DUSKLIGHT | CURRENT | NO | 2026-12-15 |
|| DUSK-009 | Screenshot — Dusklight issue #2 | `knowledge-operations/PROJECTS/Project Dusklight/Screenshot_20261105_212753_Dusklight.jpg` | Evidence | Hermes | PROJECT DUSKLIGHT | CURRENT | NO | 2026-12-15 |

### Project Documentation — LIFELINE
| Doc ID | Name | Path | Category | Owner | Project | Status | Sensitive | Last Modified |
|--------|------|------|----------|-------|---------|--------|-----------|---------------|
| LIF-001 | LIFELINE baseline | `project-lifeline/BASELINE_REPORT.md` | Documentation | Hermes | LIFELINE | CURRENT | NO | 2026-12-15 |
| LIF-002 | LIFELINE API contract | `project-lifeline/API_CONTRACT.md` | Documentation | Hermes | LIFELINE | CURRENT | NO | 2026-12-14 |

### Agent Review Reports
| Doc ID | Name | Path | Category | Owner | Project | Status | Sensitive | Last Modified |
|--------|------|------|----------|-------|---------|--------|-----------|---------------|
| REV-001 | Aider bridge code review | `knowledge-operations/AGENTS/AIDER/aider_bridge_review.md` | Review | Aider | PROJECT ZERO | CURRENT | NO | 2026-12-15 |
| REV-002 | DeepSeek architecture audit | `knowledge-operations/AGENTS/DEEPSEEK/deepseek_final_audit.md` | Review | DeepSeek | PROJECT ZERO | CURRENT | NO | 2026-12-15 |
| REV-003 | DeepSeek architecture review | `knowledge-operations/AGENTS/DEEPSEEK/deepseek_architecture_review.md` | Review | DeepSeek | PROJECT ZERO | CURRENT | NO | 2026-12-15 |
| REV-004 | Pi technical verification | `knowledge-operations/AGENTS/PI/pi_verification_report.md` | Review | Pi | PROJECT ZERO | CURRENT | NO | 2026-12-15 |

### Technical Documentation
| Doc ID | Name | Path | Category | Owner | Project | Status | Sensitive | Last Modified |
|--------|------|------|----------|-------|---------|--------|-----------|---------------|
| TECH-001 | A2A integrations | `docs/current-a2a-integrations.md` | Technical | PROJECT ZERO | PROJECT ZERO | CURRENT | NO | 2026-12-14 |
| TECH-002 | Bridge migration analysis | `docs/d2-bridge-migration-analysis.md` | Technical | PROJECT ZERO | PROJECT ZERO | CURRENT | NO | 2026-12-14 |

### Agent Handshake
| Doc ID | Name | Path | Category | Owner | Project | Status | Sensitive | Last Modified |
|--------|------|------|----------|-------|---------|--------|-----------|---------------|
| AGENT-001 | Agent handshake | `agent-handshake.md` | Documentation | OpenCode | All | CURRENT | NO | 2026-12-14 |

### Hermes Context
| Doc ID | Name | Path | Category | Owner | Project | Status | Sensitive | Last Modified |
|--------|------|------|----------|-------|---------|--------|-----------|---------------|
| HERMES-001 | Hermes context | `.hermes.md` | Configuration | Hermes | All | CURRENT | NO | 2026-12-14 |

## Sensitive File Exclusions

The following files contain credentials and are registered here but NOT copied into the knowledge base:

| File | Reason | Action |
|------|--------|--------|
| `/data/data/ai.antigem/files/home/.pi/agent/models.json` | Shared NVIDIA API key | Reference only, do not copy content |
| `/data/data/ai.antigem/files/home/.dsh/.credentials.yaml` | DeepSeek credentials | Reference only, do not copy content |
| `/root/.hermes/config.yaml` | Fallback provider key references | Reference only, do not copy content |
| `/root/.hermes/auth.json` | Authentication data | Reference only, do not copy content |
| `/root/.hermes/.env` | Secrets | Reference only, do not copy content |
| `/root/ai-workspace/.opencode-server-password` | OpenCode server password | Reference only, do not copy content |

## Conflicts and Duplicates

### Duplicate Workspaces
- `/root/ai-workspace/` and `/data/data/ai.antigem/files/home/ai-workspace/` — Same Git repository, different paths
- `/root/hermes-source/` and `/data/data/ai.antigem/files/home/hermes-source/` — Same source tree, different paths

### Duplicate Backup Files
Multiple `.bak` and `.before-*` files in `/root/ai-workspace/` root. Recommended: move to `/root/ai-workspace/backups/`.

### Architectural Conflict
All six agents share a single NVIDIA API key → single rate-limit bottleneck affecting all agents simultaneously.

---

*End of DOCUMENT_REGISTRY.md*
