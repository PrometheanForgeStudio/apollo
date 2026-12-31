"""Install the program that lets Claude Code answer in Apollo's chat (claude-agent-acp).

    python -m tools.core.claude_acp_setup --yes      (in packages/pipeline; about 0.18 GB)

It brings the Claude Agent SDK and its own copy of Claude Code, which are under Anthropic's terms.
Every package is pinned with its checksum in `locks/claude-acp/`, and no install script is run.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

from hephaestus import locate

VERSION = "0.120.1"          # as in locks/claude-acp/package.json
SIZE_GB = 0.18
NODE_MAJOR = 22              # what the adapter asks for
LOCK = Path(__file__).resolve().parent / "locks" / "claude-acp"


def folder() -> Path:
    """The server looks here too (`features/studio.py`)."""
    override = os.environ.get("APOLLO_CLAUDE_ACP_DIR")
    return Path(override).expanduser() if override else Path.home() / "apollo" / "engines" / "claude-agent-acp"


def program() -> Path:
    return folder() / "node_modules" / ".bin" / ("claude-agent-acp.cmd" if os.name == "nt" else "claude-agent-acp")


def ours() -> Path:
    """Written before the download, so a half-made folder can still be removed."""
    return folder() / ".apollo"


def marker() -> Path:
    """Written once everything is in."""
    return folder() / f"installed-{VERSION}"


def installed() -> bool:
    return marker().is_file() and program().is_file()


def node_too_old() -> bool:
    """Whether the Node.js found is older than the adapter runs on. False when there is none."""
    node = locate.find("node", env_var="APOLLO_NODE")
    if not node:
        return False
    try:
        said = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=30).stdout
        return int(said.strip().lstrip("v").split(".")[0]) < NODE_MAJOR
    except (OSError, ValueError, subprocess.SubprocessError):
        return False


def install() -> None:
    npm = locate.find("npm", env_var="APOLLO_NPM")
    if not npm:
        raise RuntimeError("install Node.js first: npm was not found")
    if node_too_old():
        raise RuntimeError(f"it needs Node.js {NODE_MAJOR} or newer: update yours first")
    if folder().is_dir() and any(folder().iterdir()) and not ours().is_file():
        raise RuntimeError(f"{folder()} holds something Apollo did not put there: move it away first")
    folder().mkdir(parents=True, exist_ok=True)
    ours().write_text("made by Apollo\n", encoding="utf-8")
    marker().unlink(missing_ok=True)
    for name in ("package.json", "package-lock.json"):
        shutil.copyfile(LOCK / name, folder() / name)
    subprocess.run([npm, "ci", "--ignore-scripts", "--no-audit", "--no-fund"], cwd=folder(), check=True)
    marker().write_text("installed\n", encoding="utf-8")
    print(f"ready: {program()}", flush=True)


def remove() -> None:
    """Only a folder Apollo made: it holds the marker."""
    if not ours().is_file():
        raise RuntimeError(f"{folder()} is not a folder Apollo made: not removed")
    shutil.rmtree(folder())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--yes", action="store_true", help="download about 0.18 GB without asking")
    if not ap.parse_args().yes:
        print("This downloads about 0.18 GB, under Anthropic's terms. Run again with --yes to agree.")
        return 1
    install()
    return 0


if __name__ == "__main__":
    sys.exit(main())
