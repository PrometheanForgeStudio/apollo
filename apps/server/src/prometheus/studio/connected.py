"""The apps you start or open beside Apollo, and whether they are up.

Models, engines and command-line tools belong to the pipeline's providers and components, not here.
"""

import os
import socket
from pathlib import Path

from prometheus.studio.models import kiln_url
from prometheus.studio.projects import Project


def _port(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.4):
            return True
    except OSError:
        return False


def _tool(id: str, name: str, role: str, state: str, detail: str, **extra: str | None) -> dict:
    return {"id": id, "name": name, "role": role, "state": state, "detail": detail, **extra}


def _folder(env: str, default: str) -> Path:
    return Path(os.environ.get(env) or Path.home() / default).expanduser()


def _state(found: bool) -> str:
    return "installed" if found else "missing"


def integrations(project: Project) -> list[dict]:
    kiln = kiln_url(project)
    kiln_up = bool(kiln) and _port(int(kiln.rsplit(":", 1)[1]))
    furnace = _folder("APOLLO_ASSETFURNACE_DIR", "assetfurnace")
    furnace_up, sprite_up, unreal_up = _port(8777), _port(7860), _port(8737)
    return [
        _tool(
            "kiln",
            "Kiln Studio",
            "Review models, pin notes, compare builds, approve",
            "running" if kiln_up else "unknown",
            f"Serving at {kiln}" if kiln_up else "Not running for this project",
            url=kiln if kiln_up else None,
            start="/kiln studio (in Claude Code), from the game repository",
        ),
        _tool(
            "assetfurnace",
            "AssetFurnace",
            "Pixal3D picture-to-3D engine, finish, rig, skins",
            "running" if furnace_up else _state(furnace.is_dir()),
            "Viewer on port 8777" if furnace_up else str(furnace),
            url="http://127.0.0.1:8777" if furnace_up else None,
            start=str(furnace / "lab"),
        ),
        _tool(
            "unreal",
            "Unreal Editor",
            "The game. Installs need it closed",
            "running" if unreal_up else "unknown",
            "MCP server on port 8737" if unreal_up else "No MCP server on port 8737",
        ),
        _tool(
            "ngensprite",
            "NgenSprite",
            "Pixel art and 2D sprites",
            "running" if sprite_up else "unknown",
            "Serving on port 7860" if sprite_up else "Not running",
            url="http://127.0.0.1:7860" if sprite_up else None,
            start="ngensprite serve",
        ),
    ]
