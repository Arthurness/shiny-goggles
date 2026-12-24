#!/usr/bin/env python3
"""
ARTHURCORP Knowledge Operations - Dashboard Generator
Scans knowledge-operations subfolders and generates a consolidated PROJECT_DASHBOARD.md
"""

import os
import json
from datetime import datetime

KB_ROOT = "/root/ai-workspace/knowledge-operations"
DASHBOARD_PATH = os.path.join(KB_ROOT, "PROJECT_DASHBOARD.md")

SUBDIRS = [
    "PROJECTS",
    "RESEARCH",
    "TECHNICAL_DOCUMENTATION",
    "DECISIONS",
    "AUDIT_LOGS",
    "ARCHIVE",
    "TEMPLATES",
    "SCRIPTS",
]

def scan_dir(sub):
    path = os.path.join(KB_ROOT, sub)
    if not os.path.exists(path):
        return []
    items = []
    for root, _, files in os.walk(path):
        for f in files:
            if f.endswith(('.md', '.json', '.txt', '.py')):
                full_p = os.path.join(root, f)
                rel_p = os.path.relpath(full_p, KB_ROOT)
                mtime = os.path.getmtime(full_p)
                items.append({
                    "path": rel_p,
                    "size": os.path.getsize(full_p),
                    "modified": datetime.fromtimestamp(mtime).strftime('%Y-%m-%d %H:%M:%S')
                })
    items.sort(key=lambda x: x["modified"], reverse=True)
    return items

def main():
    print(f"Scanning knowledge-operations at {KB_ROOT}...")
    data = {}
    total_files = 0
    for sub in SUBDIRS:
        files = scan_dir(sub)
        data[sub] = files
        total_files += len(files)

    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    content = []
    content.append(f"# ARTHURCORP Knowledge Operations Dashboard")
    content.append(f"**Generated**: {timestamp}")
    content.append(f"**Total Tracked Files**: {total_files}\n")

    for sub in SUBDIRS:
        files = data[sub]
        content.append(f"## {sub} ({len(files)} files)")
        if not files:
            content.append("*No entries found.*\n")
        else:
            content.append("| File | Modified | Size (bytes) |")
            content.append("|---|---|---|")
            for item in files[:10]: # top 10 recent
                content.append(f"| `{item['path']}` | {item['modified']} | {item['size']} |")
            if len(files) > 10:
                content.append(f"\n*...and {len(files) - 10} more files.*\n")
            content.append("")

    dashboard_text = "\n".join(content)
    with open(DASHBOARD_PATH, "w", encoding="utf-8") as f:
        f.write(dashboard_text)

    print(f"Dashboard successfully generated at {DASHBOARD_PATH}")

if __name__ == "__main__":
    main()
