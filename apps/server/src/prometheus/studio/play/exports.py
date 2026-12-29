"""Where an export goes, which code it holds, and whether there is one to play."""

import json
import re
from pathlib import Path

from prometheus.studio.play import engines
from prometheus.studio.play.engines.base import Engine
from prometheus.studio.play.model import PlayError
from prometheus.studio.projects import Project


def output(data_dir: Path, project: Project, folder: Path, name: str, build: str | None) -> Path:
    preset = next((p for p in engines.presets(folder) if p["name"] == name), None)
    if not preset:
        raise PlayError(f"The game has no export preset called {name!r}")
    file = preset["file"]
    if file in ("", ".", ".."):
        raise PlayError(f"Give the preset {name!r} an export path in Godot: it names the file")
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "preset"
    place = f"{slug}-{build}" if build else slug
    return data_dir / "studio" / "exports" / project.name / place / file


def marker(output: Path) -> Path:
    """Says that the export beside it ended well, and which code it holds."""
    return output.parent.with_name(f"{output.parent.name}.json")


def made(output: Path) -> bool:
    """Whether an export left something. Unreal names its files itself."""
    return output.exists() or any(output.parent.glob("*/*"))


def finished(
    data_dir: Path,
    project: Project,
    folder: Path,
    name: str,
    build: str | None,
    engine: Engine,
) -> tuple[Path, dict | None]:
    """The export of a preset that can be played here, and the code it holds."""
    found = output(data_dir, project, folder, name, build)
    preset = next(p for p in engines.presets(folder) if p["name"] == name)
    engine.check_playable(preset, found)
    try:
        code = json.loads(marker(found).read_text("utf-8"))["code"]
    except (OSError, ValueError, KeyError):
        code = False
    if code is False or not made(found):
        raise PlayError(f"Export {name!r} first: there is no finished build of it")
    return found, code
