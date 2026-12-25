"""The studios, engines and tools the pipelines use, and whether they are up."""

import os
import shutil
import socket
import subprocess
from pathlib import Path

from prometheus.studio.models import kiln_url
from prometheus.studio.projects import Project


def _port(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.4):
            return True
    except OSError:
        return False


def _version(command: str) -> str | None:
    program = shutil.which(command)
    if program is None:
        return None
    try:
        done = subprocess.run(
            [program, "--version"],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=8,
            stdin=subprocess.DEVNULL,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    lines = (done.stdout or done.stderr).strip().splitlines()
    return lines[0] if done.returncode == 0 and lines else None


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
    ace = _folder("APOLLO_ACESTEP_DIR", "ACE-Step-1.5")
    mlx = Path.home() / ".venv" / "mlx315" / "bin"
    furnace_up, sprite_up, unreal_up = _port(8777), _port(7860), _port(8737)
    blender = _version("blender")
    tools = [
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
            "blender",
            "Blender",
            "Builds, repairs, bakes, contact sheets",
            _state(bool(blender)),
            blender or "blender is not on PATH",
        ),
        _tool(
            "flux",
            "FLUX.2 klein 4B (MLX)",
            "Concepts, side views, textures, UI pictures",
            _state(mlx.is_dir()),
            str(mlx),
        ),
        _tool("acestep", "ACE-Step 1.5", "Music and stingers", _state(ace.is_dir()), str(ace)),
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
    compilers = (
        ("kiln3d", "KILN (kiln3d.dev)", "3D models written as text", "kiln-gen"),
        ("pagan", "PAGAN (pagan.top)", "Pixel-art sprites written as text", "pagan-gen"),
        ("segan", "SEGAN (segan.top)", "Sound effects and music written as text", "segan-gen"),
    )
    for id, name, role, command in compilers:
        version = _version(os.environ.get(f"APOLLO_{id.upper()}") or command)
        detail = version or f"Not installed: pipx install {command}"
        tools.append(_tool(id, name, role, _state(bool(version)), detail))
    return tools
