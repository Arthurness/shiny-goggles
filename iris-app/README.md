# Iris — ARTHURCORP Workshop Messenger & A2A Fleet Coordinator

Iris is a cute, bubbly, energetic desktop assistant that lives on your screen and coordinates with the ARTHURCORP A2A bridge fleet (OpenCode, Aider, Pi, DeepSeek Harness, Cline) to dispatch tasks and report results.

## Features

- **Desktop mate behavior**: Floating, draggable window that lives on your desktop
- **A2A bridge integration**: Send tasks to any of 5 specialist agents
- **Chat interface**: Bubbly chat with Iris narrating what she's doing
- **Task management**: Track tasks from queued → running → completed/failed
- **Agent health monitoring**: Auto-detect which bridges are online/offline
- **Local persistence**: Task history survives restart (JSON storage)
- **Cross-platform**: Windows (.exe) and Android (.apk)

## Personality

Iris is your enthusiastic workshop messenger:
- "Ooh, a new task! Let me grab that for you!"
- "All done! Here's what OpenCode cooked up!"
- "Oopsie! Let me try that again!"
- "I'm here if you need me! <3"

## Prerequisites

1. **ARTHURCORP workshop running** with all 5 A2A bridges:
   - OpenCode: `http://127.0.0.1:4100/`
   - Aider: `http://127.0.0.1:4101/`
   - Pi: `http://127.0.0.1:4102/`
   - DeepSeek Harness: `http://127.0.0.1:4103/`
   - Cline: `http://127.0.0.1:4106/`

2. **Node.js** installed (for Electron desktop app)

3. **NVIDIA_API_KEY** configured (or available in Pi's models.json)

## Quick Start (Windows Desktop)

```bash
# Clone or navigate to the iris-app directory
cd /root/ai-workspace/iris-app

# Install dependencies
npm install

# Run in development mode
npm start

# Build Windows .exe installer
npm run build
```

The built installer will be in `dist/`.

## Android Build

```bash
cd iris-app/android

# Build debug APK
./gradlew assembleDebug

# The APK will be at:
# app/build/outputs/apk/debug/app-debug.apk
```

## File Structure

```
iris-app/
├── main.js              # Electron main process
├── preload.js           # IPC bridge
├── iris-a2a-client.js   # A2A bridge client
├── task-queue.js        # Task management
├── index.html           # Main UI
├── style.css            # Global styles
├── iris-config.json     # Bridge URLs + personality config
├── package.json         # Node.js project config
├── ui/
│   ├── app.js           # Main UI logic
│   ├── chat.css         # Chat styles
│   ├── tasklist.css     # Task list styles
│   └── animations.css   # Iris animations (bounce, spin, celebrate)
├── android/
│   ├── AndroidManifest.xml
│   ├── build.gradle
│   ├── MainActivity.kt
│   ├── ChatActivity.kt
│   └── DatabaseHelper.kt
└── assets/
    └── icon.png         # App icon (add your own)
```

## Architecture Docs

See `../iris-architecture/` for:
- `architecture.md` — Full system architecture
- `api-contract.md` — Bridge API specification
- `error-handling.md` — Failure modes and mitigations

## How Iris Works

1. You type a task in the chat input
2. Iris sends it to your selected bridge via POST
3. Iris narrates: "Sending to OpenCode..." → "OpenCode is thinking..." → "OpenCode is done!"
4. The result appears in chat and the task list
5. Task status updates: queued → running → completed/failed
6. Everything is saved locally so you can restart and see your history

## Troubleshooting

| Problem | Solution |
|---------|----------|
| Bridge shows offline | Start the bridge: `python3 {agent}-a2a-bridge.py --port {port}` |
| Task fails with NVIDIA error | Bridge auto-falls back to stdlib; check bridge logs |
| App won't launch | Run `npm install` first, then `npm start` |
| Android APK won't install | Enable "Install from unknown sources" on your device |

## Collaborator

Built with ❤️ by Iris, ARTHURCORP Workshop Messenger & A2A Fleet Coordinator.
