"""Whether the person lets agents run a game without being asked."""

import json
import threading
from pathlib import Path

_lock = threading.Lock()


def _unattended_file(data_dir: Path) -> Path:
    # In Apollo's data, never in the game: an agent that writes the game must not set this.
    return data_dir / "studio" / "unattended.json"


def unattended(data_dir: Path, project: str) -> bool:
    """Whether the person lets agents run this game without being asked each time."""
    try:
        found = json.loads(_unattended_file(data_dir).read_text("utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(found, list) and project in found


def set_unattended(data_dir: Path, project: str, on: bool) -> None:
    path = _unattended_file(data_dir)
    with _lock:
        try:
            found = set(json.loads(path.read_text("utf-8")))
        except (OSError, ValueError, TypeError):
            found = set()
        found = found | {project} if on else found - {project}
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(sorted(found)), "utf-8")
