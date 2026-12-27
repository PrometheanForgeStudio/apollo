"""What an agent is making, to look at while it works: the open Blender's viewport, and the
newest files in the library. Both are read-only, and work whichever agent is doing the making."""

import json
import socket
import tempfile
import threading
from pathlib import Path

from prometheus.studio.projects import Project

PORT = 9876  # where the Blender MCP add-on listens (tools/core/blender_mcp.py)
WAIT_S = 5.0
SHOWN = {
    ".glb",
    ".gltf",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".wav",
    ".mp3",
    ".ogg",
    ".flac",
    ".mp4",
    ".webm",
    ".mov",
}
MOST = 50

# Sent to the add-on, which runs it on Blender's main thread.
CAPTURE = """
import bpy
window = bpy.context.window_manager.windows[0]
areas = [a for a in window.screen.areas if a.type == "VIEW_3D"]
if areas:
    area = max(areas, key=lambda a: a.width * a.height)
    with bpy.context.temp_override(window=window, area=area):
        bpy.ops.screen.screenshot_area(filepath={path!r})
result = {{"views": len(areas)}}
"""

_one_at_a_time = threading.Lock()


class Busy(Exception):
    """Blender is there but gave no picture now."""


def screenshot(port: int = PORT) -> bytes | None:
    """The largest 3D viewport of the open Blender as a PNG, or None when no Blender listens."""
    # One capture at a time, however many tabs ask: each one stops Blender for a moment.
    if not _one_at_a_time.acquire(blocking=False):
        raise Busy("Another picture is being taken")
    try:
        with tempfile.TemporaryDirectory(prefix="apollo-viewport-") as folder:
            target = Path(folder) / "viewport.png"
            request = {
                "type": "execute",
                "code": CAPTURE.format(path=str(target)),
                "strict_json": True,
            }
            reply = bytearray()
            with socket.socket() as connection:
                connection.settimeout(WAIT_S)
                try:
                    connection.connect(("127.0.0.1", port))
                except OSError:
                    return None
                try:
                    connection.sendall(json.dumps(request).encode() + b"\0")
                    while b"\0" not in reply and (chunk := connection.recv(65536)):
                        reply.extend(chunk)
                except OSError:
                    raise Busy("Blender is busy") from None
            try:
                answer = json.loads(reply.partition(b"\0")[0])
            except ValueError:
                raise Busy("Blender gave no answer") from None
            if answer.get("status") != "ok" or not target.is_file():
                raise Busy("Blender has no 3D view to show")
            return target.read_bytes()
    finally:
        _one_at_a_time.release()


def files(project: Project, asset: str, version: str) -> dict:
    """One version's files to look at, newest first. Empty when there are none."""
    found = []
    for path in (project.library / asset / version).glob("**/*"):
        if path.suffix.lower() not in SHOWN:
            continue
        rest = path.relative_to(project.library / asset / version).parts
        if any(part.startswith(".") for part in rest):
            continue
        try:
            found.append((path.stat().st_mtime, "/".join(rest)))
        except OSError:  # renamed or removed while looking
            continue
    if not found:
        return {}
    try:
        name = json.loads((project.library / asset / "asset.json").read_text("utf-8"))["name"]
    except (OSError, ValueError, KeyError):
        name = asset
    listed = [{"path": path, "updated": written} for written, path in sorted(found, reverse=True)]
    return {"asset": asset, "version": version, "name": name, "files": listed[:MOST]}


def latest(project: Project) -> dict:
    """The version holding the most recently written file to look at, as `files` gives it."""
    newest: tuple[float, str, str] | None = None
    for path in project.library.glob("*/v[0-9][0-9][0-9][0-9]/**/*"):
        if path.suffix.lower() not in SHOWN:
            continue
        asset, version, *rest = path.relative_to(project.library).parts
        if asset.startswith(".") or any(part.startswith(".") for part in rest):
            continue
        try:
            written = path.stat().st_mtime
        except OSError:
            continue
        if newest is None or written > newest[0]:
            newest = (written, asset, version)
    return files(project, newest[1], newest[2]) if newest else {}
