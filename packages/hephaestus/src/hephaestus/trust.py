"""What a person approved to run: a file or folder, by the hash they were shown."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path


def path() -> Path:
    override = os.environ.get("APOLLO_NODE_APPROVALS")
    return Path(override).expanduser() if override else Path.home() / "apollo" / "node-approvals.json"


def _read() -> dict:
    try:
        data = json.loads(path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}          # unreadable means nobody has approved
    return data if isinstance(data, dict) else {}


def _save(data: dict) -> None:
    target = path()
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_suffix(".tmp")
    part.write_text(json.dumps(data, indent=2), encoding="utf-8")
    part.replace(target)


def approved(what: Path, digest: str) -> bool:
    record = _read().get(str(what.resolve()))
    return isinstance(record, dict) and bool(digest) and record.get("hash") == digest


def record(what: Path, digest: str) -> None:
    when = datetime.now(timezone.utc).isoformat(timespec="seconds")
    _save({**_read(), str(what.resolve()): {"hash": digest, "at": when}})


def forget(what: Path) -> None:
    data = _read()
    if data.pop(str(what.resolve()), None) is not None:
        _save(data)
