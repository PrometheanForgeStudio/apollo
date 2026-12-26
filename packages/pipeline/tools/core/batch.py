"""A batch: a list of assets to make that share a target, a tier and a style. The list is stored and
the assets are created; an agent then works through them, and each script still waits for a person.

    <library>/batches/<id>.json    apollo.batch/1
"""

from __future__ import annotations

import re

from tools.core import quality
from tools.core.assets import Library
from tools.core.storage import new_id, now, read_json, write_json

SCHEMA = "apollo.batch/1"
LIMIT = 50
METHODS = {"scripted": 30_000, "marketplace": 20_000, "ai": 70_000, "geometry-nodes": 40_000}
"""Tokens an agent spends on one asset, roughly, by method; a hard one takes half as much again."""
_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")


def _folder(library: Library):
    return library.root / "batches"


def create(library: Library, spec: dict) -> dict:
    title = str(spec.get("title") or "").strip()
    items = spec.get("items")
    if not title or not isinstance(items, list) or not 1 <= len(items) <= LIMIT:
        raise ValueError(f"give a title and 1 to {LIMIT} items")
    shared = {k: spec[k] for k in ("target", "tier", "style") if spec.get(k)}
    wanted = []
    for item in items:          # all checked before anything is created
        if not isinstance(item, dict) or not str(item.get("name") or "").strip():
            raise ValueError("each item needs a name")
        method = item.get("method") or "scripted"
        if method not in METHODS:
            raise ValueError(f"method is one of {', '.join(METHODS)}")
        wanted.append({"name": str(item["name"]).strip()[:200], "category": item.get("category") or "prop",
                       "brief": str(item.get("brief") or "")[:4000], "method": method})
    palette = str(spec.get("palette") or "")[:2000]
    for item in wanted:
        library.check_meta({"category": item["category"], **shared})
    made = []
    for item in wanted:
        asset = library.create(item["name"], item["category"], spec.get("engine") or "godot", item["brief"])
        library.update(asset["id"], shared)
        made.append({**item, "asset_id": asset["id"]})
    tokens = sum(METHODS[i["method"]] for i in made)
    record = {"schema": SCHEMA, "id": new_id(title), "title": title[:200], **shared, "palette": palette,
              "items": made, "tokens_estimate": [tokens, tokens * 3 // 2], "created_at": now()}
    write_json(_folder(library) / f"{record['id']}.json", record)
    return show(library, record["id"])


def _state(library: Library, asset_id: str) -> dict:
    """Where one item stands, read from its asset: nothing about progress is stored in the batch."""
    try:
        summary = library.summary(asset_id)
    except KeyError:
        return {"state": "deleted"}
    latest = summary.get("latest_version")
    if not latest:
        return {"state": "to do"}
    record = library.get_version(asset_id, latest["version"])
    status = "interrupted" if latest.get("interrupted") else latest["status"]
    state = {"completed": "done", "awaiting-approval": "waiting for you", "planned": "queued"}.get(status, status)
    return {"state": state, "version": latest["version"], "error": record.get("error")}


def show(library: Library, batch_id: str) -> dict:
    if not _ID.fullmatch(batch_id):
        raise ValueError("bad batch id")
    path = _folder(library) / f"{batch_id}.json"
    if not path.is_file():
        raise ValueError(f"no batch {batch_id}")
    record = read_json(path)
    record["items"] = [{**item, **_state(library, item["asset_id"])} for item in record["items"]]
    counts: dict[str, int] = {}
    for item in record["items"]:
        counts[item["state"]] = counts.get(item["state"], 0) + 1
    record["counts"] = counts
    return record


def listing(library: Library) -> list[dict]:
    if not _folder(library).is_dir():
        return []
    out = [show(library, p.stem) for p in _folder(library).glob("*.json") if _ID.fullmatch(p.stem)]
    return sorted(out, key=lambda b: b["created_at"], reverse=True)
