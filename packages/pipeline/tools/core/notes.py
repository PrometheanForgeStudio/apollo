"""Change requests pinned on an asset: <library>/<asset-id>/notes.json.

What a person wrote is stored. Whether a note was acted on is read from the versions made for it
(`change-3d`, param `notes`), so no run has to edit this file and a failed change reads as open.
"""

from __future__ import annotations

import json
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


def parse_detail(value: str | None) -> dict:
    """What a pin hit and where it was seen from. Only the known parts, each checked; a JSON object
    with `normal` [x,y,z], `object` and `material` names, `camera` {position, target}, and for a pin on
    a moving part `node` (a bone or mesh name) with `local` [x,y,z] in that node's own space."""
    if not value:
        return {}
    try:
        data = json.loads(value)
    except ValueError:
        data = None
    if not isinstance(data, dict):
        raise ValueError("a pin's detail is a JSON object")

    def triple(v):
        good = isinstance(v, list) and len(v) == 3 and all(
            isinstance(x, (int, float)) and math.isfinite(x) for x in v)
        return [float(x) for x in v] if good else None

    out: dict = {}
    if normal := triple(data.get("normal")):
        out["normal"] = normal
    for name in ("object", "material"):
        if isinstance(data.get(name), str) and data[name]:
            out[name] = data[name][:200]
    local = triple(data.get("local"))
    if local and isinstance(data.get("node"), str) and data["node"]:
        out["node"], out["local"] = data["node"][:200], local
    camera = data.get("camera")
    if isinstance(camera, dict):
        position, target = triple(camera.get("position")), triple(camera.get("target"))
        if position and target:
            out["camera"] = {"position": position, "target": target}
    return out


def add(library: Library, asset_id: str, version: str, text: str, point: str | None = None,
        by: str = "", detail: str | None = None) -> dict:
    library.get_version(asset_id, version)
    path = _path(library, asset_id)
    with FileLock(path.with_suffix(".lock")):
        notes = _read(path)
        number = 1 + max((int(n["id"][1:]) for n in notes), default=0)
        note = {"id": f"n{number}", "version": version, "text": _text(text), "point": parse_point(point),
                "status": "open", "replies": [], "created_at": now(), "created_by": by,
                **parse_detail(detail)}
        write_json(path, {"schema": SCHEMA, "notes": [*notes, note]})
    return note


def attach(library: Library, asset_id: str, note_id: str, picture: Path, closeup: bool = False) -> None:
    """Keep the view a note was written from, or a close-up of its pin."""
    path = _path(library, asset_id)
    if not picture.is_file() or picture.stat().st_size > 5_000_000:
        raise ValueError("a screenshot is a png of at most 5 MB")
    with FileLock(path.with_suffix(".lock")):
        notes = _read(path)
        note = next((n for n in notes if n["id"] == note_id), None)
        if note is None:
            raise AssetNotFound(f"{asset_id} note {note_id}")
        target = library.asset_dir(asset_id) / "note-shots" / f"{note_id}{'-close' if closeup else ''}.png"
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(picture, target)
        note["closeup" if closeup else "screenshot"] = True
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


def open_count(library: Library, asset_id: str) -> int:
    """Notes nobody has closed, without reading every version."""
    try:
        return sum(note["status"] == "open" for note in _read(_path(library, asset_id)))
    except (AssetNotFound, OSError, ValueError, KeyError):
        return 0


def seed(library: Library, asset_id: str, source: str | None, change: str) -> None:
    """A variation's first notes, on the v0001 about to be copied: what should be different, and the
    original's open notes."""
    copied = [n for n in _read(_path(library, source)) if n["status"] == "open"] if source else []
    wanted = [{"text": change.strip(), "point": None}] if change.strip() else []
    wanted += [{k: n[k] for k in ("text", "point", "normal", "object", "material") if k in n} for n in copied]
    if not wanted:
        return
    path = _path(library, asset_id)
    with FileLock(path.with_suffix(".lock")):
        notes = _read(path)
        for extra in wanted:
            notes.append({**extra, "id": f"n{len(notes) + 1}", "version": "v0001", "status": "open",
                          "replies": [], "created_at": now(), "created_by": "variation"})
        write_json(path, {"schema": SCHEMA, "notes": notes})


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
        if record.get("pipeline") not in ("change-3d", "copy-3d"):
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
                made_by = "change" if record["pipeline"] == "change-3d" else "source"
                done = record.get("stages", {}).get(made_by, {}).get("status") == "completed"
                state = "changed" if done else "waiting"
        # Blender is z-up; the point was picked on the glTF model, which is y-up.
        p = note.get("point")
        out.append({**note, "state": state, "changed_in": changed_in, "last_error": error,
                    "point_blender": [p[0], -p[2], p[1]] if p else None})
    return out
