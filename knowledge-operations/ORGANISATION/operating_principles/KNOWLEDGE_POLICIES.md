# KNOWLEDGE POLICIES — ARTHURCORP

## Mandatory Policies

The following policies are mandatory for all agents and all knowledge management activities:

| ID | Policy | Description |
|----|--------|-------------|
| P1 | Preserve useful knowledge | Knowledge must be accumulated, not repeatedly rediscovered |
| P2 | Never fabricate | Do not fabricate facts, verification results, agent reviews, or test results |
| P3 | Never discard history | Never silently discard historical information |
| P4 | No credential exposure | Never expose API keys, tokens, passwords, or private credentials in the knowledge base |
| P5 | No unnecessary private info | Never store unnecessary private information |
| P6 | Reported ≠ Verified | Never confuse reported information with verified information |
| P7 | No unauthorised overwrites | Never overwrite another agent's authoritative configuration without approval |
| P8 | No duplicate truth | Never allow duplicate documents to become competing sources of truth |
| P9 | Record decisions | Always record important architectural decisions |
| P10 | Maintain handovers | Always maintain project handovers between agents |
| P11 | Identify sources | Always identify the source of important knowledge |
| P12 | Record verification dates | Always record when important technical information was last verified |
| P13 | Usable during outages | Keep the knowledge base usable during inference outages |
| P14 | Backup before changes | Keep backups before significant modifications |
| P15 | Prefer reversible | Prefer reversible changes |

## Verification Statuses

| Status | Definition |
|--------|------------|
| VERIFIED | Directly tested or confirmed |
| SOURCE_CONFIRMED | Supported by an authoritative source |
| REPORTED | Stated by an agent or user but not independently verified |
| INFERRED | Reasoned from available evidence |
| UNVERIFIED | Insufficient evidence |
| SUPERSEDED | Previously correct but replaced |

## Document Statuses

| Status | Definition |
|--------|------------|
| CURRENT | Accurate, up-to-date, in use |
| NEEDS_REVIEW | May be accurate but requires verification |
| OUTDATED | No longer accurate or relevant |
| DUPLICATE | Same content exists elsewhere |
| CONFLICTING | Contradicts another document |
| INCOMPLETE | Missing required sections or information |
| SUPERSEDED | Replaced by a newer document |
| ARCHIVED | Historical, no longer active |
| UNVERIFIED | Content cannot be confirmed |

## Knowledge Categories

| Category | Examples | Owner |
|----------|----------|-------|
| Organisational | Identity, structure, operating principles, shared procedures, global policies | Hermes |
| Project | Objectives, status, architecture, requirements, progress, decisions, known problems | Project owner |
| Agent | Role, capabilities, configuration references, responsibilities, lessons learned | Individual agent |
| Technical | Architecture, installation, commands, file paths, dependencies, ports, APIs, databases, recovery | OpenCode / Pi |
| Historical | Superseded decisions, previous configurations, resolved incidents, failed approaches | Hermes / Archive |

## Agent Knowledge Responsibilities

### Hermes
- Load organisational knowledge, shared team memory, active project context, relevant technical procedures
- Coordinate knowledge capture and distribution
- Verify organisational integration and agent adoption

### OpenCode
- Load relevant project architecture, development conventions, technical implementation history, outstanding engineering tasks
- Lead technical infrastructure implementation
- Test indexing, automation, and retrieval

### Aider
- Load relevant project documentation, coding conventions, known bugs and fixes, previous implementation decisions
- Focus on documentation integrity, safe file changes, and testing
- Test data integrity and safe updates

### Pi
- Load organisational context, assigned project knowledge, relevant research and verification history
- Independently investigate and verify the existing environment
- Independently verify technical and operational claims

### DeepSeek Harness
- Load relevant project history, architecture and technical records, previous audit findings
- Independently verify important information
- Audit high-impact architectural and technical knowledge
- Identify contradictions and challenge unsupported assumptions

## Knowledge Capture Triggers

Agents must capture knowledge when they:
- Discover a new technical fact
- Complete an installation
- Resolve an error
- Identify a failed approach
- Change a configuration
- Make an architectural decision
- Complete a project milestone
- Modify an important document
- Discover a new limitation
- Identify a security issue
- Change a workflow
- Conduct a useful investigation
- Hand work to another agent

## Capture Requirements

Each captured item must include:
- What happened
- What was discovered
- Why it matters
- Which project is affected
- Which agents are affected
- Relevant files and paths
- Commands or procedures involved
- Whether the information was verified
- Evidence supporting the discovery
- Date and time
- Follow-up actions

---

*End of KNOWLEDGE_POLICIES.md*
