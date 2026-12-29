"""The notes a person or an agent pins on an asset, and their pictures."""

import json
from pathlib import Path

from prometheus.studio.assets.ids import ASSET_ID, NOTE, VERSION, check
from prometheus.studio.pipeline import run_json
from prometheus.studio.projects import Project


def notes(project: Project, asset_id: str) -> list:
    return run_json(project, "asset", "note", "list", check(ASSET_ID, asset_id, "asset id"))


def add_note(
    project: Project,
    asset_id: str,
    version: str,
    text: str,
    point: list[float] | None,
    by: str,
    detail: dict | None = None,
) -> dict:
    args = [
        check(ASSET_ID, asset_id, "asset id"),
        f"--version={check(VERSION, version, 'version')}",
        f"--text={text}",
        f"--by={by}",
    ]
    if point:
        args.append("--point=" + ",".join(str(float(v)) for v in point))
    if detail:
        args.append("--detail=" + json.dumps(detail)[:2000])
    return run_json(project, "asset", "note", "add", *args)


def reply_note(project: Project, asset_id: str, note_id: str, text: str, by: str) -> dict:
    ids = [check(ASSET_ID, asset_id, "asset id"), check(NOTE, note_id, "note id")]
    return run_json(project, "asset", "note", "reply", *ids, f"--text={text}", f"--by={by}")


def set_note(project: Project, asset_id: str, note_id: str, status: str) -> dict:
    ids = [check(ASSET_ID, asset_id, "asset id"), check(NOTE, note_id, "note id")]
    if status not in ("open", "done", "declined"):
        raise ValueError("status is open, done or declined")
    return run_json(project, "asset", "note", "set", *ids, status)


def note_shot(project: Project, asset_id: str, note_id: str, closeup: bool = False) -> Path | None:
    check(ASSET_ID, asset_id, "asset id")
    name = check(NOTE, note_id, "note id") + ("-close" if closeup else "")
    path = project.library / asset_id / "note-shots" / f"{name}.png"
    return path if path.is_file() else None


def set_note_shot(
    project: Project, asset_id: str, note_id: str, source: Path, closeup: bool = False
) -> dict:
    ids = [check(ASSET_ID, asset_id, "asset id"), check(NOTE, note_id, "note id")]
    extra = ["--closeup"] if closeup else []
    return run_json(project, "asset", "note", "shot", *ids, str(source), *extra)
