"""What the agent on each task is doing, from the chats of the task's branch.

Only what the server saw: whether a reply is being written, whether it waits for the person, the
agent's own plan and the last tool it called. There is no estimate of how far along it is.
"""

import json
from pathlib import Path
from typing import Any

from sqlmodel import Session

from prometheus.db.models import AiConversation
from prometheus.studio import builds
from prometheus.studio.projects import Project


def _latest(events: list[str | None], kind: str) -> Any:
    """The data of the reply's newest event of `kind`, or None."""
    start = f"event: {kind}\ndata: "
    for event in reversed(events):
        if event and event.startswith(start):
            return json.loads(event[len(start) :])
    return None


def _of_chat(app: Any, db: Session, chat: str) -> dict | None:
    """None for a chat nothing was said in yet."""
    turn = app.turns.get(chat)
    running = app.turns.running(chat)
    if not running:
        row = db.get(AiConversation, chat)
        if not row or not (turn or row.transcript or row.history):
            return None
    events = turn.events if turn else []
    waiting = bool(app.asks.waiting(chat)) or bool(turn and not running and turn.stopped_for_person)
    if waiting:
        state = "waiting"
    elif running:
        state = "running"
    else:
        state = "failed" if turn and turn.errors else "replied"
    plan = _latest(events, "plan") or []
    step = next((s["content"] for s in plan if s["status"] == "in_progress"), "")
    tool = _latest(events, "tool") or {}
    return {
        "conversation_id": chat,
        "state": state,
        "done": sum(s["status"] == "completed" for s in plan),
        "total": sum(s["status"] != "cancelled" for s in plan),
        "step": step,
        "tool": tool.get("name", "") if running else "",
    }


def of_tasks(app: Any, db: Session, data_dir: Path, project: Project) -> dict[str, dict]:
    """By task id, for the tasks with an open branch that an agent was asked to work on.
    With several people's chats on one branch, the one at work is shown."""
    order = {"running": 0, "waiting": 1, "failed": 2, "replied": 3}
    found: dict[str, dict] = {}
    for task_id, build_id in builds.open_builds(data_dir, project).items():
        chats = builds.get(data_dir, project, build_id)["conversations"].values()
        states = [s for c in chats if (s := _of_chat(app, db, c))]
        if states:
            found[task_id] = min(states, key=lambda s: order[s["state"]])
    return found
