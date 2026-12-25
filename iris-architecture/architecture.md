# Iris Desktop Companion — Architecture Document

## Overview

Iris is ARTHURCORP's desktop companion agent — a cute, bubbly, energetic task coordinator that lives on the user's desktop/mobile screen and coordinates with the ARTHURCORP A2A bridge fleet (OpenCode, Aider, Pi, DeepSeek Harness, Cline) to dispatch tasks and report results.

## System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Iris Desktop App                         │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────┐    │
│  │   Chat UI   │  │ Task List   │  │  Agent Status   │    │
│  │   (UI)      │  │  (UI)       │  │   (UI)          │    │
│  └──────┬──────┘  └──────┬──────┘  └─────────────────┘    │
│         │                │                                 │
│  ┌──────▼──────┐  ┌──────▼──────┐                         │
│  │ IrisA2AClient│  │ Task Queue  │                         │
│  │   (JS)       │  │   (JS)      │                         │
│  └──────┬──────┘  └──────┬──────┘                         │
│         │                │                                 │
│  ┌──────▼────────────────▼──────┐                         │
│  │      Electron Main           │                         │
│  │  (main.js - IPC handler)     │                         │
│  └──────┬───────────────────────┘                         │
│         │ IPC                                               │
│  ┌──────▼──────┐  ┌─────────────┐  ┌─────────────────┐    │
│  │   HTTP      │  │  Health     │  │  IPC → Frontend  │    │
│  │   Client    │  │  Monitor    │  │  (task updates)  │    │
│  └──────┬──────┘  └─────────────┘  └─────────────────┘    │
│         │                                                    │
│  ┌──────▼──────┐  ┌─────────────┐                          │
│  │ OpenCode    │  │  A2A Bridge │                          │
│  │   4100      │  │   Fleet     │                          │
│  │ Aider       │  │             │                          │
│  │   4101      │  │   Ports:    │                          │
│  │ Pi          │  │   4100-4106 │                          │
│  │   4102      │  │             │                          │
│  │ DeepSeek    │  │             │                          │
│  │   4103      │  └─────────────┘                          │
│  │ Cline       │                                           │
│  │   4106      │                                           │
│  └─────────────┘                                           │
└─────────────────────────────────────────────────────────────┘
```

## Component Details

### IrisA2AClient (`iris-a2a-client.js`)
- Single class that wraps all bridge communication
- POSTs tasks to `http://127.0.0.1:{port}/` with JSON payload
- Auto-detects Electron IPC vs fetch (works in both Electron and browser)
- 60s timeout per request
- Returns `{success, result, error}`

### Task Queue (`task-queue.js`)
- In-memory task storage with full CRUD
- Task lifecycle: `queued → running → completed/failed`
- Task fields: id, agent, prompt, priority, context_id, status, result, error, timestamps
- Methods: `addTask()`, `getTaskById()`, `getTasks()`, `getTasksByStatus()`

### Health Monitor (`control-centre/health-monitor.js`)
- Polls each bridge's `/health` endpoint every 30s
- Tracks online/offline status per bridge
- Callback on status change for UI updates
- Fail-fast 5s timeout per health check

### Bridge Status UI (`control-centre/bridge-status.js`)
- Renders per-agent online/offline indicators
- Updates reactively when health monitor detects changes

## Data Flow

```
User types task → IrisApp.handleSend() → TaskQueue.addTask()
                              ↓
                    IrisA2AClient.sendTask()
                              ↓
                    POST to bridge endpoint
                              ↓
                    Bridge processes task (NVIDIA inference)
                              ↓
                    Response returns to Iris
                              ↓
                    IrisApp.showIrisMessage() + renderTasks()
                              ↓
                    Task saved to localStorage/electron-store
```

## Config Schema (`iris-config.json`)

```json
{
  "app": { "name": "Iris", "version": "1.0.0" },
  "bridges": {
    "opencode": { "name": "OpenCode", "url": "http://127.0.0.1:4100/", ... },
    "aider": { "name": "Aider", "url": "http://127.0.0.1:4101/", ... },
    "pi": { "name": "Pi", "url": "http://127.0.0.1:4102/", ... },
    "deepseek": { "name": "DeepSeek Harness", "url": "http://127.0.0.1:4103/", ... },
    "cline": { "name": "Cline", "url": "http://127.0.0.1:4106/", ... }
  },
  "health": { "check_interval_ms": 30000, "timeout_ms": 5000 },
  "templates": { ...personality and appearance config... }
}
```

## Error Handling Strategy

| Failure Mode | Detection | Fallback |
|-------------|-----------|----------|
| Bridge not running | `/health` returns non-200 | Show as offline, don't route tasks |
| Bridge hangs on task | 60s request timeout | Show error, allow retry |
| NVIDIA API 404 | Bridge returns error | Bridge already falls back to stdlib |
| Network down | fetch throws | Show "Bridge unreachable" |

## Build Targets

| Platform | Stack | Command | Output |
|----------|-------|---------|--------|
| Windows | Electron + TypeScript | `npm install && npm run build` | `.exe` (NSIS installer) |
| Android | Flutter or Kotlin | `flutter build apk` or `gradle assembleDebug` | `.apk` |

## Verification Checklist

- [ ] All 5 bridges return HTTP 200 on `/health`
- [ ] Iris app launches and shows floating window
- [ ] Task sent via Iris → bridge receives it → result returns
- [ ] Chat shows Iris narration ("Sending to Pi...", "Pi is done!")
- [ ] Task list shows status progression
- [ ] Restart Iris → task history persists
- [ ] Kill one bridge → Iris shows it as offline
- [ ] Build `.exe` on Windows → installs and runs
