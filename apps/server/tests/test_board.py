"""The task fields the board edits, and what it is told about each task's agent."""

from types import SimpleNamespace

import pytest

from prometheus.assistant.turns import Turn
from prometheus.db.models import AiConversation
from prometheus.studio import activity, task_list
from prometheus.studio.projects import Project, ProjectError


def _project(folder):
    (folder / "apollo").mkdir()
    return Project("game", folder, folder=folder)


def test_task_fields(tmp_path):
    project = _project(tmp_path)
    task = task_list.add_task(project, "Jump", priority="high", subtasks=[{"title": " land "}])
    assert task["priority"] == "high"
    assert task["subtasks"] == [{"title": "land", "done": False}]

    task_list.edit_task(
        project,
        task["id"],
        detail="from the design",
        assignee="sam",
        subtasks=[{"title": "land", "done": True}],
        assets=["hero", "hero", " "],
    )
    (changed,) = task_list.tasks(project)
    assert changed["title"] == "Jump" and changed["assignee"] == "sam"
    assert changed["subtasks"][0]["done"] and changed["assets"] == ["hero"]

    task_list.edit_task(project, task["id"], detail="", priority="", assets=[])
    (changed,) = task_list.tasks(project)
    assert (changed["detail"], changed["priority"], changed["assets"]) == ("", "", [])
    assert changed["subtasks"], "what is left out stays"

    with pytest.raises(ProjectError):
        task_list.edit_task(project, task["id"], priority="urgent")


def test_board_route(admin, tmp_path):
    folder = tmp_path / "game"
    folder.mkdir()
    assert admin.post("/api/studio/projects/open", json={"path": str(folder)}).status_code == 200
    new = {"title": "Jump", "priority": "low"}
    task = admin.post("/api/studio/overview/tasks", json=new).json()
    change = {"title": "Jump higher", "subtasks": [{"title": "tune", "done": True}]}
    assert admin.patch(f"/api/studio/overview/tasks/{task['id']}", json=change).status_code == 204
    (shown,) = admin.get("/api/studio/board").json()["tasks"]
    assert (shown["title"], shown["priority"], shown["agent"]) == ("Jump higher", "low", None)
    assert shown["subtasks"] == [{"title": "tune", "done": True}] and shown["waits_for"] == []


class FakeTurns(dict):
    def running(self, chat):
        return chat in self and not self[chat].ended


def test_agent_state():
    rows = {"quiet": AiConversation(id="quiet", user_id=1)}
    rows["busy"] = AiConversation(id="busy", user_id=1)
    rows["spoken"] = AiConversation(id="spoken", user_id=1, history="[]")
    db = SimpleNamespace(get=lambda _model, key: rows.get(key))
    turn = Turn(1, lambda _kind: None, [])
    app = SimpleNamespace(
        turns=FakeTurns(busy=turn), asks=SimpleNamespace(waiting=lambda _chat: [])
    )

    assert activity._of_chat(app, db, "quiet") is None
    assert activity._of_chat(app, db, "spoken")["state"] == "replied"

    steps = [
        {"id": "1", "content": "a", "status": "completed"},
        {"id": "2", "content": "b", "status": "in_progress"},
    ]
    turn.add("plan", steps)
    turn.add("tool", {"id": "t", "name": "start_game"})
    found = activity._of_chat(app, db, "busy")
    assert found["state"] == "running" and (found["done"], found["total"]) == (1, 2)
    assert (found["step"], found["tool"]) == ("b", "start_game")

    turn.add("waiting", None)
    turn.ended = True
    assert activity._of_chat(app, db, "busy")["state"] == "waiting"
