"""Kiln models under source-assets/models: their builds, review sheets, approval and notes."""

import json
import re
from pathlib import Path
from urllib.parse import quote

import httpx2

from prometheus.studio.files import kind
from prometheus.studio.projects import Project

NAME = re.compile(r"^[a-z0-9][a-z0-9-]*$")


def _json(file: Path) -> dict | None:
    try:
        data = json.loads(file.read_text("utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _names(folder: Path) -> list[str]:
    try:
        return sorted(p.name for p in folder.iterdir() if not p.name.startswith("."))
    except OSError:
        return []


def _round(name: str) -> int:
    return int(name[1:])


def _rounds(folder: Path) -> list[str]:
    found = [n for n in _names(folder / "review") if re.fullmatch(r"b\d+", n)]
    return sorted(found, key=_round, reverse=True)


def _summary(base: Path, name: str) -> dict | None:
    folder = base / name
    spec = _json(folder / "model.json")
    if spec is None:
        return None
    rel = f"source-assets/models/{name}"
    rounds = _rounds(folder)
    refs = [f"{rel}/ref/{n}" for n in _names(folder / "ref") if kind(n) == "image"]
    sheet = next(
        (
            f"{rel}/review/{r}/sheets/all.png"
            for r in rounds
            if (folder / "review" / r / "sheets" / "all.png").is_file()
        ),
        None,
    )
    front = next((r for r in refs if r.endswith("/front.png")), refs[0] if refs else None)
    return {
        "name": name,
        "type": spec.get("type") or "model",
        "brief": spec.get("brief") or "",
        "height": spec.get("height"),
        "approved": _json(folder / "approval.json"),
        "rounds": rounds,
        "refs": refs,
        "thumbnail": sheet or front,
    }


def list_models(project: Project) -> list[dict]:
    base = project.source_assets / "models"
    return [s for n in _names(base) if NAME.match(n) and (s := _summary(base, n))]


def read_model(project: Project, name: str) -> dict | None:
    base = project.source_assets / "models"
    summary = _summary(base, name) if NAME.match(name) else None
    if summary is None:
        return None
    rel = f"source-assets/models/{name}"
    detail = []
    for round_name in summary["rounds"]:
        folder = base / name / "review" / round_name
        here = f"{rel}/review/{round_name}"
        names = _names(folder)
        detail.append(
            {
                "name": round_name,
                "sheets": [
                    f"{here}/sheets/{n}" for n in _names(folder / "sheets") if kind(n) == "image"
                ],
                "models": [f"{here}/{n}" for n in names if kind(n) == "model"],
                "logs": [f"{here}/{n}" for n in names if n.endswith(".log")],
            }
        )
    finals = [f"{rel}/{n}" for n in _names(base / name) if kind(n) == "model"]
    return {**summary, "rounds_detail": detail, "finals": finals}


def kiln_url(project: Project) -> str | None:
    """Where Kiln Studio says it listens, if it serves this project. Loopback only."""
    info = _json(project.source_assets / "models" / ".kiln-studio" / "server.json")
    url = (info or {}).get("url")
    if not isinstance(url, str) or not re.match(r"^http://(127\.0\.0\.1|localhost):\d+/?$", url):
        return None
    return url.rstrip("/")


def kiln_notes(project: Project, name: str) -> dict | None:
    """Notes on a model and all its builds, or None when Kiln Studio isn't running."""
    url = kiln_url(project)
    if url is None:
        return None
    entry = re.compile(rf"^{re.escape(name)}(/review/(b\d+)/{re.escape(name)})?$")
    notes: list[dict] = []
    newest: tuple[int, str] | None = None
    try:
        with httpx2.Client(base_url=url, timeout=2.5) as client:
            for asset in client.get("/api/assets").json().get("assets", []):
                found = entry.match(str(asset.get("id", "")))
                if not found:
                    continue
                build = found.group(2) or "final"
                number = int(build[1:]) if found.group(2) else 0
                if newest is None or number > newest[0]:
                    newest = (number, asset["id"])
                reply = client.get(f"/api/asset/{quote(asset['id'], safe='')}")
                if reply.is_success:
                    notes += [{**n, "on": build} for n in reply.json().get("notes", [])]
    except (httpx2.HTTPError, ValueError):
        return None
    notes.sort(key=lambda n: str(n.get("created", "")), reverse=True)
    link = f"{url}/#{quote(newest[1], safe='/')}" if newest else url
    return {"notes": notes, "url": link}
