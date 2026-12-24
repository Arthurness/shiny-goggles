#!/usr/bin/env python3
"""
discover.py — PROJECT KNOWLEDGE automated document discovery script.

Performs read-only discovery of the ARTHURCORP environment and updates
the document registry. Does NOT modify any existing files.

Usage:
    python3 discover.py [--json] [--output <file>]

Safety:
- Read-only: does not modify any existing files
- Does not read secrets or credentials
- Does not follow symlinks outside authorised scope
- Does not scan unrelated private application data
"""

import json
import os
import sys
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

# Authorised root directories for discovery
AUTHORISED_ROOTS = [
    Path("/root/ai-workspace"),
    Path("/root/.hermes"),
    Path("/root/hermes-source"),
    Path("/data/data/ai.antigem/files/home"),
    Path("/data/data/ai.antigem/files/usr"),
]

# Sensitive file patterns — registered but content excluded
SENSITIVE_PATTERNS = [
    "**/.env",
    "**/auth.json",
    "**/models.json",          # Contains NVIDIA API key
    "**/.credentials.yaml",    # Contains DeepSeek credentials
    "**.opencode-server-password",
    "**/.opencode-server-password",
]

# Files and directories to skip entirely
SKIP_PATTERNS = [
    "__pycache__",
    ".git",
    ".gitignore",
    ".lock",
    ".bak",
    ".pyc",
    ".db",
    ".db-wal",
    ".db-shm",
    "node_modules",
    ".venv",
]

# Known document extensions
DOC_EXTENSIONS = {".md", ".py", ".sh", ".json", ".yaml", ".yml", ".toml", ".cfg", ".ini", ".html", ".css", ".js", ".ts"}


def is_sensitive(path: Path) -> bool:
    """Check if a file matches sensitive patterns."""
    name = path.name.lower()
    for pattern in SENSITIVE_PATTERNS:
        if pattern.startswith("**"):
            suffix = pattern[2:]
            if str(path).lower().endswith(suffix):
                return True
        if name == pattern.lower():
            return True
    return False


def should_skip(path: Path) -> bool:
    """Check if a path should be skipped."""
    parts = path.parts
    for skip in SKIP_PATTERNS:
        if skip in parts:
            return True
    return False


def discover_files() -> List[Dict[str, Any]]:
    """Discover all relevant files in authorised roots."""
    discovered = []

    for root in AUTHORISED_ROOTS:
        if not root.exists():
            continue
        for path in root.rglob("*"):
            try:
                if path.is_symlink():
                    # Don't follow symlinks outside authorised scope
                    target = Path(os.readlink(path))
                    if not target.is_absolute() or not any(
                        str(target).startswith(str(r)) for r in AUTHORISED_ROOTS
                    ):
                        continue
                if should_skip(path):
                    continue
                if path.is_file():
                    stat = path.stat()
                    sensitive = is_sensitive(path)
                    discovered.append({
                        "path": str(path),
                        "name": path.name,
                        "type": "file",
                        "size": stat.st_size,
                        "modified": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
                        "sensitive": sensitive,
                        "extension": path.suffix.lower(),
                        "is_document": path.suffix.lower() in DOC_EXTENSIONS,
                    })
            except (OSError, PermissionError):
                continue

    return sorted(discovered, key=lambda x: x["path"])


def generate_registry(discovered: List[Dict[str, Any]]) -> str:
    """Generate markdown document registry from discovered files."""
    lines = []
    lines.append("# Document Registry — Auto-Generated")
    lines.append("")
    lines.append(f"Generated: {datetime.now(timezone.utc).isoformat()}")
    lines.append(f"Total files discovered: {len(discovered)}")
    lines.append(f"Sensitive files: {sum(1 for d in discovered if d['sensitive'])}")
    lines.append("")

    # Group by extension
    by_ext: Dict[str, List[Dict[str, Any]]] = {}
    for d in discovered:
        ext = d["extension"] or "(no extension)"
        by_ext.setdefault(ext, []).append(d)

    for ext in sorted(by_ext.keys()):
        files = by_ext[ext]
        lines.append(f"## {ext.upper()} Files ({len(files)})")
        lines.append("")
        lines.append("| Path | Size | Sensitive |")
        lines.append("|------|------|-----------|")
        for d in files:
            sens = "YES" if d["sensitive"] else "NO"
            lines.append(f"| {d['path']} | {d['size']} | {sens} |")
        lines.append("")

    return "\n".join(lines)


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="PROJECT KNOWLEDGE document discovery")
    parser.add_argument("--json", action="store_true", help="Output JSON instead of markdown")
    parser.add_argument("--output", type=str, help="Output file path")
    args = parser.parse_args()

    discovered = discover_files()

    if args.json:
        output = json.dumps(discovered, indent=2)
    else:
        output = generate_registry(discovered)

    if args.output:
        with open(args.output, "w") as f:
            f.write(output)
        print(f"Discovery results written to {args.output}")
    else:
        print(output)


if __name__ == "__main__":
    main()
