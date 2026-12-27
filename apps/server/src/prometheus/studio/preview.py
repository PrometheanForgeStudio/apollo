"""What an agent is making, to look at while it works: the last build picture, and the
newest files in the library. Both are read-only, and work whichever agent is doing the making."""

import json
import time

from prometheus.studio.projects import Project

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
RECENT_S = 15 * 60


def build_picture(project: Project) -> bytes | None:
    """The picture of the newest build script's result, or None when none ran lately."""
    newest = max(
        project.library.glob("*/scripts/look/views.png"),
        key=lambda p: p.stat().st_mtime,
        default=None,
    )
    if not newest or time.time() - newest.stat().st_mtime > RECENT_S:
        return None
    return newest.read_bytes()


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
