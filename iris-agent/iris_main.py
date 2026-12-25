#!/usr/bin/env python3
"""
Iris — ARTHURCORP Autonomous Agent Launcher
============================================
Starts the Iris API server and desktop overlay UI.
"""

import os
import sys
import subprocess
import threading
import time
from pathlib import Path

IRIS_AGENT_DIR = Path(__file__).parent


def start_api_server():
    """Start the Iris API server on port 4111."""
    api_path = IRIS_AGENT_DIR / "iris_api.py"
    subprocess.run([sys.executable, str(api_path)])


def start_desktop_ui():
    """Start the Iris desktop overlay UI."""
    ui_path = IRIS_AGENT_DIR / "iris_desktop_ui.html"
    # Try to open in default browser
    try:
        import webbrowser
        webbrowser.open(f"file://{ui_path}")
    except Exception:
        pass


def main():
    print("=" * 60)
    print("  Iris — ARTHURCORP Autonomous Agent")
    print("  Chief Messenger & Task Coordinator")
    print("=" * 60)
    print()
    print("Starting Iris API server on port 4111...")
    print("Starting Iris desktop UI...")
    print()

    # Start API server in a thread
    api_thread = threading.Thread(target=start_api_server, daemon=True)
    api_thread.start()

    # Wait a moment for API to start
    time.sleep(2)

    # Open desktop UI
    start_desktop_ui()

    print()
    print("Iris is online!")
    print("  - API: http://127.0.0.1:4111")
    print("  - Desktop UI: opened in browser")
    print()
    print("Press Ctrl+C to stop Iris.")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nIris shutting down...")


if __name__ == "__main__":
    main()
