"""Clones the plugins Apollo ships with (`plugins` in app.json) into `.plugins/`, for what runs
without the installed ones: tests, CI, the command line and an image built to start offline.

    python3 scripts/plugins.py

The app itself installs them on its first start (docs/DEVELOPMENT.md).
"""

import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "apps/server/src/prometheus/app.json"


def fetch(address: str, ref: str) -> None:
    where = ROOT / ".plugins" / address.rstrip("/").rsplit("/", 1)[-1]
    if where.is_dir():
        git = ["git", "-C", str(where)]
        have = subprocess.run([*git, "tag", "--points-at", "HEAD"], capture_output=True, text=True)
        changed = subprocess.run([*git, "status", "--porcelain"], capture_output=True, text=True)
        if ref in have.stdout.split():
            return print(f"{where} is at {ref}")
        if changed.stdout.strip():
            raise SystemExit(f"{where} has changes of yours; not replacing it")
        shutil.rmtree(where)
    # Line endings as committed: the app checks a plugin's files by their hash.
    subprocess.run(["git", "-c", "core.autocrlf=false", "clone", "--quiet", "--depth", "1",
                    "--branch", ref, address, str(where)], check=True)
    print(f"{where} is at {ref}")


def main() -> None:
    for plugin in json.loads(APP.read_text(encoding="utf-8"))["plugins"]:
        fetch(plugin["address"], plugin["ref"])


if __name__ == "__main__":
    main()
