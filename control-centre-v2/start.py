#!/usr/bin/env python3
"""
Control Centre v2 Startup Script
Installs dependencies and starts the backend server
"""

import subprocess
import sys
import os
import venv

BACKEND_DIR = os.path.join(os.path.dirname(__file__), "backend")
VENV_DIR = os.path.join(BACKEND_DIR, ".venv")
REQUIREMENTS = os.path.join(BACKEND_DIR, "requirements.txt")

def run(cmd, cwd=None, check=True):
    print(f"Running: {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if result.stdout:
        print(result.stdout)
    if result.stderr:
        print(result.stderr, file=sys.stderr)
    if check and result.returncode != 0:
        raise subprocess.CalledProcessError(result.returncode, cmd, result.stdout, result.stderr)
    return result

def main():
    print("=== ARTHURCORP Control Centre v2 Startup ===")
    
    # Create virtual environment if needed
    if not os.path.exists(VENV_DIR):
        print("Creating virtual environment...")
        venv.create(VENV_DIR, with_pip=True)
    
    # Determine python executable
    if sys.platform == "win32":
        python_exe = os.path.join(VENV_DIR, "Scripts", "python.exe")
        pip_exe = os.path.join(VENV_DIR, "Scripts", "pip.exe")
    else:
        python_exe = os.path.join(VENV_DIR, "bin", "python")
        pip_exe = os.path.join(VENV_DIR, "bin", "pip")
    
    # Install requirements only if fastapi not present
    try:
        subprocess.run([python_exe, "-c", "import fastapi"], check=True, capture_output=True)
        print("Dependencies already installed.")
    except Exception:
        print("Installing dependencies...")
        run([python_exe, "-m", "pip", "install", "--upgrade", "pip"])
        run([pip_exe, "install", "-r", REQUIREMENTS])
    
    # Start the server
    print("Starting Control Centre v2 on port 4110...")
    os.chdir(BACKEND_DIR)
    try:
        subprocess.run([python_exe, "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "4110"], check=True)
    except KeyboardInterrupt:
        print("\nShutting down...")

if __name__ == "__main__":
    main()