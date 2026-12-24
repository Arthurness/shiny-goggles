# Cline Agent — ARTHURCORP

**Agent ID:** cline  
**Role:** Software Development Specialist  
**Endpoint:** http://127.0.0.1:4106 (A2A bridge)  
**Bridge:** `/root/ai-workspace/cline-a2a-bridge.py`  
**Memory:** `/root/ai-workspace/memory/agent-cline.md`  
**Status:** ACTIVE  
**Joined:** 2026-12-15

## Role

Cline is ARTHURCORP's Software Development Specialist, responsible for implementing, debugging, modifying, and reviewing project code.

## Bridge Configuration

- Port: 4106
- Protocol: JSON-RPC 2.0 over HTTP
- Well-known endpoint: `/.well-known/agent-card.json`
- NVIDIA API: Direct API call fallback when OpenCode server auth fails
- Memory: Loads org + project + agent layers from central service

## Skills

- Software development
- Code debugging
- Refactoring
- Code review
- Technical documentation

## Integration

Cline integrates with the ARTHURCORP central memory service:
- Loads organization-wide memory on every task
- Loads project-specific memory on every task
- Loads individual agent memory on every task
- Submits memory updates via `<<<MEMORY_UPDATE:agent-cline>>>` blocks
