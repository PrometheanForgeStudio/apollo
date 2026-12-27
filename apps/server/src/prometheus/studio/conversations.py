"""An assistant conversation for each asset, and what such conversations have cost.

The chats themselves are the assistant's. This only remembers which one belongs to which asset,
for each user, in the data folder: chat ids mean nothing in another install, so they stay out of
the project folder.
"""

import json
from pathlib import Path

from sqlmodel import Session

from prometheus.db.models import AiConversation

MIN_CHATS = 3  # fewer say nothing about what the next one costs


def _file(data_dir: Path) -> Path:
    return data_dir / "studio" / "conversations.json"


def _read(data_dir: Path) -> dict[str, str]:
    try:
        found = json.loads(_file(data_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def _key(user_id: int, project: str, asset_id: str) -> str:
    return json.dumps([user_id, project, asset_id])


def get(db: Session, data_dir: Path, user_id: int, project: str, asset_id: str) -> str | None:
    """The user's chat about this asset, unless it was deleted."""
    found = _read(data_dir).get(_key(user_id, project, asset_id))
    row = db.get(AiConversation, found) if found else None
    return row.id if row and row.user_id == user_id else None


def keep(
    db: Session, data_dir: Path, user_id: int, project: str, asset_id: str, conversation_id: str
) -> None:
    row = db.get(AiConversation, conversation_id)
    if not row or row.user_id != user_id:
        raise ValueError("no such conversation")
    kept = _read(data_dir) | {_key(user_id, project, asset_id): conversation_id}
    target = _file(data_dir)
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(".partial")
    partial.write_text(json.dumps(kept), encoding="utf-8")
    partial.replace(target)


def estimate(db: Session, data_dir: Path) -> dict | None:
    """What asset chats cost so far, lowest to highest, or the middle half from four on. Only
    chats with a known price count: a local model or an external agent records none."""
    rows = [db.get(AiConversation, i) for i in set(_read(data_dir).values())]
    costs = sorted(row.cost_usd for row in rows if row and row.cost_usd > 0)
    if len(costs) < MIN_CHATS:
        return None
    quarter = len(costs) // 4
    return {"low": costs[quarter], "high": costs[-1 - quarter], "chats": len(costs)}
