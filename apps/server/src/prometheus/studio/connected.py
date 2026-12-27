"""The apps you start or open beside Apollo, and whether they are up.

Models, engines and command-line tools belong to the pipeline's providers and components, not here.
"""

import socket


def _port(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.4):
            return True
    except OSError:
        return False


def _tool(id: str, name: str, role: str, state: str, detail: str, **extra: str | None) -> dict:
    return {"id": id, "name": name, "role": role, "state": state, "detail": detail, **extra}


def integrations() -> list[dict]:
    sprite_up, unreal_up = _port(7860), _port(8000)
    return [
        _tool(
            "unreal",
            "Unreal Editor",
            "The game. Installs need it closed",
            "running" if unreal_up else "unknown",
            "MCP server on port 8000" if unreal_up else "No MCP server on port 8000",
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
