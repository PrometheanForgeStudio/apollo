"""Clones the engine Apollo ships with (`plugins` in app.json) into `.engine/`, for what runs
without the installed plugin: tests, CI, the command line and an image built to start offline.

    python3 scripts/engine.py

The app itself installs the plugin on its first start (docs/DEVELOPMENT.md).
"""

import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "apps/server/src/prometheus/app.json"


def main() -> None:
    plugins = json.loads(APP.read_text(encoding="utf-8"))["plugins"]
    pin = next(p for p in plugins if p["address"].endswith("/hephaestus"))
    where = ROOT / ".engine/hephaestus"
    if where.is_dir():
        git = ["git", "-C", str(where)]
        have = subprocess.run([*git, "tag", "--points-at", "HEAD"], capture_output=True, text=True)
        changed = subprocess.run([*git, "status", "--porcelain"], capture_output=True, text=True)
        if pin["ref"] in have.stdout.split():
            return print(f"{where} is at {pin['ref']}")
        if changed.stdout.strip():
            raise SystemExit(f"{where} has changes of yours; not replacing it")
        shutil.rmtree(where)
    # Line endings as committed: the app checks a plugin's files by their hash.
    subprocess.run(["git", "-c", "core.autocrlf=false", "clone", "--quiet", "--depth", "1",
                    "--branch", pin["ref"], pin["address"], str(where)], check=True)
    print(f"{where} is at {pin['ref']}")


if __name__ == "__main__":
    main()
