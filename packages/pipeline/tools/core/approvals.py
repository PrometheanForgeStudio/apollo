"""Approval gates between pipeline stages. See docs/PIPELINES.md §6.

A stage can declare `approval="before"` (needs consent before it runs) or
`approval="after"` (its outputs need consent before dependents run). When the
engine reaches an unapproved gate it pauses: the stage and the version are
marked `awaiting-approval` and the run stops with exit 0 (not a failure). The
owner reviews the stage's inputs and outputs in the Studio (`/approvals` or the
asset page) and approves or rejects; `asset resume` then continues or stops.

Approval records live in `version.json` under `approvals`:
    {"stage_id": "package", "when": "before", "state": "pending", "note": None, "at": "..."}

States: pending | approved | rejected.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from tools.core.storage import now

PENDING = "pending"
APPROVED = "approved"
REJECTED = "rejected"


@dataclass
class Approval:
    stage_id: str
    when: str                    # "before" | "after"
    state: str = PENDING         # pending | approved | rejected
    note: str | None = None
    at: str | None = None


def approval_state(record: dict, stage_id: str) -> str:
    """The current state of a stage's approval gate ("pending" when never set)."""
    for a in record.get("approvals", []):
        if a.get("stage_id") == stage_id:
            return a.get("state", PENDING)
    return PENDING


def set_approval(record: dict, stage_id: str, when: str, state: str,
                 note: str | None = None) -> None:
    """Record (or replace) a stage's approval decision."""
    now_ts = now()
    for a in record.setdefault("approvals", []):
        if a.get("stage_id") == stage_id:
            a.update(state=state, note=note, at=now_ts)
            return
    record["approvals"].append(
        {"stage_id": stage_id, "when": when, "state": state, "note": note, "at": now_ts}
    )


def pending_approvals(record: dict) -> list[dict]:
    """All gates still awaiting a decision, oldest first."""
    return [a for a in record.get("approvals", []) if a.get("state") == PENDING]
