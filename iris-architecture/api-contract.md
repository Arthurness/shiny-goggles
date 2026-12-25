# Iris API Contract

## Bridge Endpoint

All ARTHURCORP A2A bridges expose a single POST endpoint:

```
POST http://127.0.0.1:{port}/
```

### Request

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| task | string | Yes | The task description to execute |
| context | object | Yes | Context object with task metadata |

### Context Object

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| task_id | string | Yes | Unique task identifier (e.g., "iris-abc123") |
| session_id | string | Yes | Session identifier (e.g., "iris") |
| agent_id | string | Yes | Identifier of the sending agent (e.g., "iris") |
| source | string | Yes | Source of the task (e.g., "iris") |

### Example Request

```json
POST http://127.0.0.1:4100/
Content-Type: application/json

{
  "task": "Write a Python function to check if a number is prime.",
  "context": {
    "task_id": "iris-7f3a9b2c",
    "session_id": "iris",
    "agent_id": "iris",
    "source": "iris"
  }
}
```

### Response

| Field | Type | Description |
|-------|------|-------------|
| success | boolean | Whether the task completed successfully |
| result | string | The agent's response text (if successful) |
| error | string|null | Error message (if failed) |

### Example Success Response

```json
{
  "success": true,
  "result": "Here is a Python function to check if a number is prime:\n\n```python\ndef is_prime(n):\n    return n > 1 and all(n % i for i in range(2, int(n**0.5) + 1))\n```\n",
  "error": null
}
```

### Example Error Response

```json
{
  "success": false,
  "result": null,
  "error": "NVIDIA_API_KEY not configured - cannot use direct fallback"
}
```

## Health Endpoint

```
GET http://127.0.0.1:{port}/health
```

Returns HTTP 200 with JSON:
```json
{
  "status": "healthy",
  "agent": "opencode",
  "model": "nvidia/nemotron-3.5-lightning-30b-a3b",
  "provider": "nvidia"
}
```

## Bridge Ports

| Bridge | Port | Role |
|--------|------|------|
| OpenCode | 4100 | Primary Software Developer |
| Aider | 4101 | Code Editing & Git |
| Pi | 4102 | Lightweight Coding & Technical |
| DeepSeek Harness | 4103 | Reasoning & Specialist Dev |
| Cline | 4106 | Software Development & Debugging |

## Iris Gateway Endpoint (Optional)

If running the Iris Gateway server (`hermes_gateway_server.py`):

```
POST http://<device-ip>:4111/api/chat
```

Body:
```json
{
  "message": "user task text",
  "context_id": "optional-context-id",
  "history": [],
  "system": "optional system prompt"
}
```

Returns:
```json
{
  "response": "Iris's response text",
  "agent": "Hermes",
  "organisation": "ARTHURCORP",
  "context_id": "optional-context-id",
  "timestamp": "2026-12-25T..."
}
```
