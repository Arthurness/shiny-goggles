#!/usr/bin/env python3
"""
Iris Android Control — ADB-based Android device control.
Controls Android devices via ADB (Android Debug Bridge) over TCP/USB.
"""

import subprocess
import os
import time
from pathlib import Path


class IrisAndroidControl:
    """Controls Android devices via ADB."""

    def __init__(self, device_serial: str = None):
        self.device_serial = device_serial
        self.adb_path = self._find_adb()

    def _find_adb(self) -> str:
        """Find adb executable."""
        for p in ["adb", "/usr/bin/adb", "/opt/android-sdk/platform-tools/adb",
                  os.path.expanduser("~/Android/Sdk/platform-tools/adb")]:
            try:
                subprocess.run([p, "version"], capture_output=True, timeout=5)
                return p
            except Exception:
                continue
        return "adb"

    def _run_adb(self, *args) -> subprocess.CompletedProcess:
        cmd = [self.adb_path]
        if self.device_serial:
            cmd.extend(["-s", self.device_serial])
        cmd.extend(args)
        return subprocess.run(cmd, capture_output=True, text=True, timeout=30)

    def devices(self) -> list:
        """List connected Android devices."""
        result = self._run_adb("devices")
        devices = []
        for line in result.stdout.strip().split("\n")[1:]:
            if line.strip():
                parts = line.split("\t")
                if len(parts) >= 2:
                    devices.append({"serial": parts[0], "state": parts[1]})
        return devices

    def shell(self, command: str) -> str:
        """Run a shell command on the device."""
        result = self._run_adb("shell", command)
        return result.stdout

    def tap(self, x: int, y: int):
        """Tap at screen coordinates."""
        self._run_adb("shell", "input", "tap", str(x), str(y))

    def swipe(self, x1: int, y1: int, x2: int, y2: int, duration_ms: int = 300):
        """Swipe from (x1,y1) to (x2,y2)."""
        self._run_adb("shell", "input", "swipe", str(x1), str(y1),
                      str(x2), str(y2), str(duration_ms))

    def type_text(self, text: str):
        """Type text on the device."""
        self._run_adb("shell", "input", "text", text)

    def press_key(self, keycode: int):
        """Press a key by keycode."""
        self._run_adb("shell", "input", "keyevent", str(keycode))

    def press_home(self):
        self.press_key(3)

    def press_back(self):
        self.press_key(4)

    def screenshot(self, save_path: str = "/tmp/iris_android_screenshot.png") -> str:
        """Take a screenshot on the device."""
        self._run_adb("shell", "screencap", "-p", "/sdcard/iris_screenshot.png")
        self._run_adb("pull", "/sdcard/iris_screenshot.png", save_path)
        return save_path

    def get_screen_size(self) -> tuple:
        """Get device screen dimensions."""
        result = self._run_adb("shell", "wm", "size")
        # Output like: "Physical size: 1080x2400"
        for line in result.stdout.split("\n"):
            if "Physical size:" in line:
                size_str = line.split(":")[1].strip()
                w, h = size_str.split("x")
                return int(w), int(h)
        return (1080, 2400)

    def launch_app(self, package_name: str):
        """Launch an app by package name."""
        self._run_adb("shell", "am", "start", "-n", package_name)

    def get_installed_apps(self) -> list:
        """List installed packages."""
        result = self._run_adb("shell", "pm", "list", "packages")
        apps = []
        for line in result.stdout.strip().split("\n"):
            if line.startswith("package:"):
                apps.append(line.replace("package:", ""))
        return apps

    def is_device_connected(self) -> bool:
        """Check if any Android device is connected."""
        return len(self.devices()) > 0


# Singleton instance
android = IrisAndroidControl()

if __name__ == "__main__":
    print("Iris Android Control")
    devices = android.devices()
    print(f"Connected devices: {devices}")
    if devices:
        print(f"Screen size: {android.get_screen_size()}")
        print(f"Installed apps: {len(android.get_installed_apps())}")
