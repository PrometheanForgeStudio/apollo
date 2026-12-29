"""The running game: the input it is given and the pictures it gives."""

import json
import re
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

from prometheus.studio.play.model import PlayError, shots_folder
from prometheus.studio.play.session import game
from prometheus.studio.projects import Project

SHOT_TIMEOUT = 15
MAX_EVENTS = 50
MAX_PLAY_SECONDS = 60
MAX_SPEED = 4
SHOT_NAME = re.compile(r"\d{8}-\d{6}-[0-9a-f]{4}\.png")


def _number(event: dict, key: str, low: float, high: float, default: float | None = None) -> float:
    value = event.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int | float) or not low <= value <= high:
        raise PlayError(f"An event's {key} is a number from {low} to {high}")
    return float(value)


def _event(event: dict) -> dict:
    """One input event as the capture script takes it."""
    kind = event.get("type")
    if kind in ("click", "move"):
        out = {"type": kind, "x": _number(event, "x", 0, 1), "y": _number(event, "y", 0, 1)}
        return out | {"button": "right" if event.get("button") == "right" else "left"}
    if kind in ("key", "action"):
        name = event.get(kind)
        if not isinstance(name, str) or not name:
            raise PlayError(f'A "{kind}" event names its {kind}')
        return {"type": kind, kind: name[:64], "seconds": _number(event, "seconds", 0, 10, 0.1)}
    if kind == "wait":
        return {"type": kind, "seconds": _number(event, "seconds", 0, 30)}
    if kind == "speed":
        return {"type": kind, "scale": _number(event, "scale", 0, MAX_SPEED)}
    raise PlayError("An event's type is click, move, key, action, wait or speed")


def send_input(data_dir: Path, project: Project, events: list[dict]) -> None:
    """Hand the running game some input, and wait until it has taken it."""
    run = game(data_dir, project)
    if not 0 < len(events) <= MAX_EVENTS:
        raise PlayError(f"Send 1 to {MAX_EVENTS} events")
    checked = [_event(e) for e in events]
    seconds = sum(e.get("seconds", 0) for e in checked)
    if seconds > MAX_PLAY_SECONDS:
        raise PlayError(f"Send at most {MAX_PLAY_SECONDS} s of input at a time")
    if run.inputs.exists():
        raise PlayError("The game is still taking the last input")
    # Renamed into place, so the game never reads half a file.
    tmp = run.inputs.with_name("input.tmp")
    tmp.write_text(json.dumps(checked), "utf-8")
    tmp.replace(run.inputs)
    deadline = time.monotonic() + seconds + SHOT_TIMEOUT
    while time.monotonic() < deadline and not run.done:
        if not run.inputs.exists():
            return
        time.sleep(0.1)
    run.inputs.unlink(missing_ok=True)
    raise PlayError("The game didn't take the input: is it still starting, or has it closed?")


def screenshot(data_dir: Path, project: Project) -> dict:
    run = game(data_dir, project)
    folder = shots_folder(project)
    folder.mkdir(parents=True, exist_ok=True)
    # Godot would otherwise import every picture into the game.
    (folder / ".gdignore").touch()
    ignore = folder.parent / ".gitignore"
    # The rest of apollo/ is the game's design and tasks, to commit; its pictures are not.
    if not ignore.exists() and not ignore.is_symlink():
        ignore.write_text("shots/\n", "utf-8")
    name = f"{datetime.now(UTC):%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:4]}.png"
    target = folder / name
    run.request.write_text(str(target), "utf-8")
    deadline = time.monotonic() + SHOT_TIMEOUT
    size = -1
    # Done once the file has stopped growing.
    while time.monotonic() < deadline and not run.done:
        now = target.stat().st_size if target.is_file() else -1
        if now > 0 and now == size:
            return {"name": name, "build": run.build, "heard": _heard(target)}
        size = now
        time.sleep(0.2)
    run.request.unlink(missing_ok=True)
    raise PlayError("The game didn't give a picture: is it still starting?")


def _heard(picture: Path) -> dict | None:
    beside = picture.with_name(f"{picture.name}.json")
    try:
        found = json.loads(beside.read_text("utf-8"))
    except (OSError, ValueError):
        return None
    beside.unlink(missing_ok=True)
    return found if isinstance(found, dict) else None


def shot(project: Project, name: str) -> Path | None:
    if not SHOT_NAME.fullmatch(name):
        return None
    return shots_folder(project) / name
