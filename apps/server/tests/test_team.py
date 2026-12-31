"""The game team: roles, the order of tasks, the repair limit and delegating to a specialist."""

import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from test_assistant import Script, decide, new_chat, read, script, send, set_ai  # noqa: F401
from test_builds import game, identity, task_build, tasks  # noqa: F401 - fixtures

from muse_studio import team
from muse_studio.host import host
from muse_studio.projects import Project
from prometheus.studio import builds


def add(admin: TestClient, title: str, **more) -> str:
    made = admin.post("/api/studio/overview/tasks", json={"title": title, **more})
    assert made.status_code == 201, made.text
    return made.json()["id"]


def change(admin: TestClient, task: str, **body):
    return admin.patch(f"/api/studio/overview/tasks/{task}", json=body)


def test_every_built_in_role_is_read() -> None:
    found = team.roles()
    assert len(found) == len(list(host().roles.glob("*.md")))
    for role in found.values():
        assert role.description and role.instructions and role.groups, role.name
    assert [r.name for r in found.values() if r.lead] == ["producer"]


def test_a_game_adds_and_replaces_roles(tmp_path: Path) -> None:
    folder = tmp_path / "apollo" / "team"
    folder.mkdir(parents=True)
    (folder / "writer.md").write_text("---\ntitle: Bard\ntools: [design, root]\n---\nRhyme.\n")
    (folder / "broken.md").write_text("no header")
    (folder / "elsewhere.md").symlink_to(folder / "writer.md")
    found = team.roles(Project("p", None, folder=tmp_path))
    assert found["writer"].title == "Bard" and found["writer"].own
    # A tool group that doesn't exist gives nothing.
    assert found["writer"].groups == ("design",)
    assert "broken" not in found and "elsewhere" not in found


def test_a_task_waits_for_its_dependencies(admin: TestClient, game: Path) -> None:  # noqa: F811
    first = add(admin, "Door", role="level-designer")
    second = add(admin, "Key")
    assert change(admin, second, depends_on=[first]).is_success
    assert tasks(admin)[1]["waits_for"] == [first]
    refused = admin.post(f"/api/studio/overview/tasks/{second}/build")
    assert refused.status_code == 400 and "waits for: Door" in refused.json()["detail"]
    circle = change(admin, first, depends_on=[second])
    assert circle.status_code == 400 and "circle" in circle.json()["detail"]
    assert change(admin, first, role="nobody").status_code == 400
    assert change(admin, first, status="done").is_success
    assert admin.post(f"/api/studio/overview/tasks/{second}/build").is_success


def test_tests_that_keep_failing_block_the_branch(
    app: FastAPI,
    admin: TestClient,
    game: Path,  # noqa: F811
) -> None:
    _, build = task_build(admin)
    data = app.state.settings.data_dir
    builds.tested(data, build, 1, "one")
    builds.tested(data, build, 0, "passed")
    for said in ("two", "three"):
        builds.tested(data, build, 1, said)
    assert not tasks(admin)[0]["blocked"]
    builds.tested(data, build, 1, "SCRIPT ERROR: still broken")
    assert tasks(admin)[0]["blocked"]
    shown = admin.get(f"/api/studio/builds/{build}").json()
    assert "still broken" in shown["blocked"] and shown["failed_tests"] == 3
    assert admin.post(f"/api/studio/builds/{build}/retry").status_code == 204
    assert not tasks(admin)[0]["blocked"]
    record = json.loads((data / "studio" / "builds.json").read_text("utf-8"))[0]
    assert record["failed_tests"] == 0


def test_a_specialists_change_waits_for_the_admin(
    admin: TestClient,
    game: Path,  # noqa: F811
    script: Script,  # noqa: F811
) -> None:
    """The lead delegates; the specialist's write is shown as its own call and runs on approval."""
    chat = new_chat(admin)
    set_ai(admin, delegation_enabled=True)
    script.steps = [
        ("delegate_task", {"agent_name": "writer", "task": "Write the story page."}),
        ("write_design", {"page": "story", "text": "A knight."}),
        "I wrote the story page.",
        "The writer is done.",
    ]
    send(admin, chat, "Ask the writer for a story")
    page = game / "apollo" / "design" / "story.md"
    assert not page.exists()
    asked = [p for p in tool_parts(admin, chat) if p["status"] == "pending"]
    assert [(p["name"], p["agent"]) for p in asked] == [("write_design", "writer")]
    assert "A knight." in asked[0]["args"]

    decide(admin, chat, {asked[0]["id"]: True})
    assert page.read_text("utf-8") == "A knight."
    assert not [p for p in tool_parts(admin, chat) if p["status"] == "pending"]


def tool_parts(admin: TestClient, chat: str) -> list[dict]:
    return [p for m in read(admin, chat)["messages"] for p in m["parts"] if p["type"] == "tool"]


def delegate_a_write(admin: TestClient, script: Script) -> tuple[str, dict]:  # noqa: F811
    chat = new_chat(admin)
    set_ai(admin, delegation_enabled=True)
    script.steps = [
        ("delegate_task", {"agent_name": "writer", "task": "Write the story page."}),
        ("write_design", {"page": "story", "text": "A knight."}),
    ]
    send(admin, chat, "Ask the writer for a story")
    [asked] = [p for p in tool_parts(admin, chat) if p["status"] == "pending"]
    return chat, asked


def test_a_denied_specialist_changes_nothing(
    admin: TestClient,
    game: Path,  # noqa: F811
    script: Script,  # noqa: F811
) -> None:
    chat, asked = delegate_a_write(admin, script)
    script.steps = ["The admin said no.", "The writer didn't write it."]
    decide(admin, chat, {asked["id"]: False})
    assert not (game / "apollo" / "design" / "story.md").exists()
    assert not [p for p in tool_parts(admin, chat) if p["status"] == "pending"]


def test_a_new_message_drops_a_waiting_specialist(
    admin: TestClient,
    game: Path,  # noqa: F811
    script: Script,  # noqa: F811
) -> None:
    chat, _ = delegate_a_write(admin, script)
    script.steps = ["Never mind, then."]
    send(admin, chat, "Stop, forget the story")
    assert not (game / "apollo" / "design" / "story.md").exists()
    assert not [p for p in tool_parts(admin, chat) if p["status"] == "pending"]
    assert read(admin, chat)["messages"][-1]["parts"][-1]["text"] == "Never mind, then."


def test_a_task_chat_works_as_its_role(
    admin: TestClient,
    game: Path,  # noqa: F811
    script: Script,  # noqa: F811
) -> None:
    task, build = task_build(admin)
    assert change(admin, task, role="writer").is_success
    chat = new_chat(admin)
    admin.put(f"/api/studio/builds/{build}/conversation", json={"conversation_id": chat})
    script.steps = ["Ready."]
    send(admin, chat, "Go")
    assert "You work as the game's Writer." in script.instructions


def test_a_specialist_can_ask_twice(
    admin: TestClient,
    game: Path,  # noqa: F811
    script: Script,  # noqa: F811
) -> None:
    chat, first = delegate_a_write(admin, script)
    script.steps = [("write_design", {"page": "art", "text": "Ink."})]
    decide(admin, chat, {first["id"]: True})
    [second] = [p for p in tool_parts(admin, chat) if p["status"] == "pending"]
    assert second["agent"] == "writer" and "Ink." in second["args"]
    script.steps = ["Both written.", "Done."]
    decide(admin, chat, {second["id"]: True})
    pages = game / "apollo" / "design"
    assert (pages / "story.md").is_file() and (pages / "art.md").read_text("utf-8") == "Ink."
    assert not [p for p in tool_parts(admin, chat) if p["status"] == "pending"]
