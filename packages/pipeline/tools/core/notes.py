"""Change requests pinned on an asset: <library>/<asset-id>/notes.json.

What a person wrote is stored. Whether a note was acted on is read from the versions made for it
(`change-3d`, param `notes`), so no run has to edit this file and a failed change reads as open.
"""

from __future__ import annotations

import math
import shutil
from pathlib import Path

from tools.core.assets import AssetNotFound, Library
from tools.core.storage import FileLock, now, read_json, write_json

SCHEMA = "apollo.notes/1"
STATUSES = ("open", "done", "declined")
TEXT_LIMIT = 4000


def _path(library: Library, asset_id: str):
    library.get(asset_id)          # AssetNotFound for a bad or unknown id
    return library.asset_dir(asset_id) / "notes.json"


def _read(path) -> list[dict]:
    return read_json(path)["notes"] if path.exists() else []


def _text(text: str) -> str:
    text = (text or "").strip()
    if not text or len(text) > TEXT_LIMIT:
        raise ValueError(f"write between 1 and {TEXT_LIMIT} characters")
    return text


def parse_point(value: str | None) -> list[float] | None:
    """"x,y,z" in the model's own coordinates (glTF: y up)."""
    if not value:
        return None
    try:
        point = [float(v) for v in value.split(",")]
    except ValueError:
        point = []
    if len(point) != 3 or not all(math.isfinite(v) for v in point):
        raise ValueError("a point is x,y,z")
    return point


def add(library: Library, asset_id: str, version: str, text: str, point: str | None = None,
        by: str = "") -> dict:
    library.get_version(asset_id, version)
    path = _path(library, asset_id)
    with FileLock(path.with_suffix(".lock")):
        notes = _read(path)
        number = 1 + max((int(n["id"][1:]) for n in notes), default=0)
        note = {"id": f"n{number}", "version": version, "text": _text(text), "point": parse_point(point),
                "status": "open", "replies": [], "created_at": now(), "created_by": by}
        write_json(path, {"schema": SCHEMA, "notes": [*notes, note]})
    return note


def attach(library: Library, asset_id: str, note_id: str, picture: Path) -> None:
    """Keep the view a note was written from."""
    path = _path(library, asset_id)
    if not picture.is_file() or picture.stat().st_size > 5_000_000:
        raise ValueError("a screenshot is a png of at most 5 MB")
    with FileLock(path.with_suffix(".lock")):
        notes = _read(path)
        note = next((n for n in notes if n["id"] == note_id), None)
        if note is None:
            raise AssetNotFound(f"{asset_id} note {note_id}")
        target = library.asset_dir(asset_id) / "note-shots" / f"{note_id}.png"
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(picture, target)
        note["screenshot"] = True
        write_json(path, {"schema": SCHEMA, "notes": notes})


def update(library: Library, asset_id: str, note_id: str, *, reply: str | None = None,
           status: str | None = None, by: str = "") -> dict:
    if status is not None and status not in STATUSES:
        raise ValueError(f"status must be one of {', '.join(STATUSES)}")
    path = _path(library, asset_id)
    with FileLock(path.with_suffix(".lock")):
        notes = _read(path)
        note = next((n for n in notes if n["id"] == note_id), None)
        if note is None:
            raise AssetNotFound(f"{asset_id} note {note_id}")
        if reply is not None:
            note["replies"].append({"by": by, "text": _text(reply), "at": now()})
        if status is not None:
            note["status"] = status
        write_json(path, {"schema": SCHEMA, "notes": notes})
    return note


def listing(library: Library, asset_id: str) -> list[dict]:
    """Every note with `state` (open, waiting, changed, done, declined) and, once a version was made
    for it, `changed_in`."""
    asset = library.get(asset_id)
    notes = _read(_path(library, asset_id))
    made: dict[str, dict] = {}
    for version in asset["versions"]:          # oldest first, so the newest attempt wins
        try:
            record = library.get_version(asset_id, version)
        except (AssetNotFound, ValueError):
            continue
        if record.get("pipeline") != "change-3d":
            continue
        for note_id in str(record.get("params", {}).get("notes") or "").split(","):
            made[note_id.strip()] = record
    out = []
    for note in notes:
        record = made.get(note["id"])
        state, changed_in, error = note["status"], None, None
        if record and record.get("status") == "failed":
            error = f"{record['version']}: {record.get('error')}"
        if record and record.get("status") not in ("failed", "cancelled", "rejected"):
            changed_in = record["version"]
            if state == "open":
                done = record.get("stages", {}).get("change", {}).get("status") == "completed"
                state = "changed" if done else "waiting"
        # Blender is z-up; the point was picked on the glTF model, which is y-up.
        p = note.get("point")
        out.append({**note, "state": state, "changed_in": changed_in, "last_error": error,
                    "point_blender": [p[0], -p[2], p[1]] if p else None})
    return out
