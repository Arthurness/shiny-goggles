#!/usr/bin/env python3
"""
Iris Desktop Control — Mouse, keyboard, window automation for desktop control.
Uses pyautogui if available, otherwise falls back to subprocess/xdotool.
"""

import os
import sys
import subprocess
import platform
import time
from pathlib import Path


class IrisDesktopControl:
    """Controls desktop — mouse, keyboard, windows, screenshots."""

    def __init__(self):
        self.system = platform.system().lower()
        self._pyautogui = None
        self._try_import_pyautogui()

    def _try_import_pyautogui(self):
        try:
            import pyautogui
            pyautogui.FAILSAFE = False
            self._pyautogui = pyautogui
        except ImportError:
            self._pyautogui = None

    # Mouse
    def move_to(self, x: int, y: int, duration: float = 0.5):
        if self._pyautogui:
            self._pyautogui.moveTo(x, y, duration=duration)
        elif self.system == "linux":
            subprocess.run(["xdotool", "mousemove", str(x), str(y)])
        elif self.system == "windows":
            subprocess.run(["powershell", "-Command",
                           f"Add-Type -TypeDefinition 'using System.Runtime.InteropServices; "
                           f"public class C {{ [DllImport(\"user32.dll\")] public static extern bool SetCursorPos(int x, int y); }}'; "
                           f"[C]::SetCursorPos({x}, {y})"])

    def click(self, x: int = None, y: int = None, button: str = "left"):
        if self._pyautogui:
            self._pyautogui.click(x=x, y=y, button=button)
        elif self.system == "linux":
            btn = "1" if button == "left" else "3" if button == "right" else "2"
            if x is not None and y is not None:
                subprocess.run(["xdotool", "mousemove", str(x), str(y)])
            subprocess.run(["xdotool", "click", btn])
        elif self.system == "windows":
            # Simplified - would need more complex Win32 calls
            pass

    def drag_to(self, x: int, y: int, duration: float = 0.5):
        if self._pyautogui:
            self._pyautogui.dragTo(x, y, duration=duration)

    def scroll(self, clicks: int, x: int = None, y: int = None):
        if self._pyautogui:
            self._pyautogui.scroll(clicks, x=x, y=y)

    # Keyboard
    def typewrite(self, message: str, interval: float = 0.01):
        if self._pyautogui:
            self._pyautogui.write(message, interval=interval)
        elif self.system == "linux":
            subprocess.run(["xdotool", "type", message])

    def press_key(self, key: str):
        if self._pyautogui:
            self._pyautogui.press(key)
        elif self.system == "linux":
            subprocess.run(["xdotool", "key", key])

    def hotkey(self, *keys):
        if self._pyautogui:
            self._pyautogui.hotkey(*keys)
        elif self.system == "linux":
            subprocess.run(["xdotool", "key", "+".join(keys)])

    # Screenshot
    def screenshot(self, save_path: str = None) -> str:
        if self._pyautogui:
            img = self._pyautogui.screenshot()
            if save_path:
                img.save(save_path)
                return save_path
            return str(img)
        elif self.system == "linux":
            path = save_path or "/tmp/iris_screenshot.png"
            subprocess.run(["scrot", path])
            return path
        return ""

    # Window management
    def get_active_window(self) -> dict:
        if self._pyautogui:
            win = self._pyautogui.getActiveWindow()
            return {
                "title": win.title,
                "left": win.left,
                "top": win.top,
                "width": win.width,
                "height": win.height
            }
        elif self.system == "linux":
            result = subprocess.run(["xdotool", "getactivewindow", "getwindowname"],
                                    capture_output=True, text=True)
            title = result.stdout.strip()
            return {"title": title, "left": 0, "top": 0, "width": 0, "height": 0}
        return {"title": "", "left": 0, "top": 0, "width": 0, "height": 0}

    def list_windows(self) -> list:
        if self._pyautogui:
            wins = self._pyautogui.getAllWindows()
            return [{"title": w.title, "left": w.left, "top": w.top,
                     "width": w.width, "height": w.height} for w in wins]
        elif self.system == "linux":
            result = subprocess.run(["xdotool", "search", "--name", ".", "--getwindowname"],
                                    capture_output=True, text=True)
            windows = []
            for line in result.stdout.strip().split("\n"):
                if ":" in line:
                    wid, title = line.split(":", 1)
                    windows.append({"id": wid, "title": title.strip()})
            return windows
        return []


# Singleton instance
desktop = IrisDesktopControl()

if __name__ == "__main__":
    print("Iris Desktop Control")
    print(f"Active window: {desktop.get_active_window()}")
    print(f"Windows: {desktop.list_windows()[:5]}")
