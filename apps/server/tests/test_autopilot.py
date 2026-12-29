"""Tasks that start themselves and are reviewed by a second agent."""

import time
from pathlib import Path

from fastapi.testclient import TestClient
from test_assistant import Script, read, script, set_ai  # noqa: F401 - fixtures
from test_builds import copy_of, game, identity, merge, tasks  # noqa: F401 - fixtures
from test_builds import read as read_build

from prometheus.studio import autopilot


def add(admin: TestClient, title: str, **more) -> str:
    return admin.post("/api/studio/overview/tasks", json={"title": title, **more}).json()["id"]


def ready(admin: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(autopilot, "EVERY", 0.05)
    local = {"kind": "ollama", "name": "Local", "values": {"base_url": "http://127.0.0.1:1"}}
    provider = admin.post("/api/ai/providers", json=local).json()["id"]
    set_ai(admin, default_model={"provider_id": provider, "model": "m"})


def switch(admin: TestClient, on: bool = True) -> None:
    assert admin.put("/api/studio/autopilot", json={"on": on}).status_code == 204


def reach(admin: TestClient, task: str, stage: str) -> dict:
    end = time.monotonic() + 30
    found: dict = {}
    while time.monotonic() < end:
        found = next(t for t in tasks(admin) if t["id"] == task)
        if (found["auto"] or {}).get("stage") == stage:
            return found
        time.sleep(0.05)
    raise AssertionError(f"never {stage}: {found}")


def builder(app, script: Script, text: str) -> None:  # noqa: F811
    """Make the fake builder's reply also change a file, in the one open working copy."""
    plain = script.__call__

    async def working(messages, info):
        if script.steps and script.steps[0] == "BUILD":
            copies = (app.state.settings.data_dir / "studio" / "worktrees").iterdir()
            copy = max(copies, key=lambda c: c.stat().st_ctime_ns)
            (copy / "door.txt").write_text(text)
            script.steps[0] = "Built it."
        async for piece in plain(messages, info):
            yield piece

    script.__class__ = type("Working", (Script,), {"__call__": lambda self, m, i: working(m, i)})


def asked(script: Script, n: int) -> str:  # noqa: F811
    return str(script.requests[n][-1].parts[-1].content)


def test_a_ready_task_is_built_reviewed_and_left_to_merge(
    app,
    admin: TestClient,
    game: Path,  # noqa: F811
    script: Script,  # noqa: F811
    monkeypatch,
) -> None:
    ready(admin, monkeypatch)
    door = add(admin, "Door")
    key = add(admin, "Key")
    linked = admin.patch(f"/api/studio/overview/tasks/{key}", json={"depends_on": [door]})
    assert linked.is_success
    builder(app, script, "open")
    script.steps = ["BUILD", "Fine.\nVERDICT: approve"]
    switch(admin)

    found = reach(admin, door, "ready")
    assert found["auto"]["round"] == 1 and found["build"]
    assert "Work on this task: Door" in asked(script, 0)
    assert "+open" in asked(script, 1) and "You work as the game's Reviewer" in script.instructions
    # What depends on it waits for the merge.
    assert next(t for t in tasks(admin) if t["id"] == key)["auto"] is None
    assert not (game / "door.txt").exists()

    switch(admin, False)
    version = read_build(admin, found["build"])["version"]
    assert merge(admin, found["build"], version).is_success
    assert (game / "door.txt").read_text() == "open"


def test_what_the_reviewer_refuses_goes_back_to_the_builder(
    app,
    admin: TestClient,
    game: Path,  # noqa: F811
    script: Script,  # noqa: F811
    monkeypatch,
) -> None:
    ready(admin, monkeypatch)
    door = add(admin, "Door")
    builder(app, script, "open")
    refusal = "The door has no handle.\nVERDICT: changes"
    script.steps = ["BUILD", refusal, "BUILD", refusal, "BUILD", refusal]
    switch(admin)

    found = reach(admin, door, "stopped")
    assert found["auto"]["reason"] == "rounds" and found["auto"]["round"] == 3
    assert "no handle" in found["auto"]["detail"]
    assert "no handle" in asked(script, 2)
    assert not script.steps


def test_no_change_no_review_and_no_verdict_no_approval(
    app,
    admin: TestClient,
    game: Path,  # noqa: F811
    script: Script,  # noqa: F811
    monkeypatch,
) -> None:
    ready(admin, monkeypatch)
    idle = add(admin, "Nothing")
    script.steps = ["I did nothing."]
    switch(admin)
    assert reach(admin, idle, "stopped")["auto"]["reason"] == "no_changes"

    door = add(admin, "Door")
    builder(app, script, "open")
    script.steps = ["BUILD", "Looks good to me"]
    # The stopped task keeps its branch, so only the new one can be worked on.
    assert reach(admin, door, "stopped")["auto"]["reason"] == "no_verdict"


def test_a_task_that_needs_the_person_says_so(
    admin: TestClient,
    game: Path,  # noqa: F811
    script: Script,  # noqa: F811
    monkeypatch,
) -> None:
    ready(admin, monkeypatch)
    door = add(admin, "Door")
    script.steps = [
        ("search_tools", {"queries": ["write design"]}),
        ("write_design", {"page": "story", "text": "A knight."}),
    ]
    switch(admin)
    end = time.monotonic() + 30
    while not (tasks(admin)[0]["auto"] or {}).get("waiting"):
        assert time.monotonic() < end
        time.sleep(0.05)
    assert reach(admin, door, "building")["auto"]["waiting"]
    assert not (game / "apollo" / "design" / "story.md").exists()


def test_priority_goes_first_and_a_persons_task_is_left(
    admin: TestClient,
    game: Path,  # noqa: F811
    script: Script,  # noqa: F811
    monkeypatch,
) -> None:
    ready(admin, monkeypatch)
    theirs = add(admin, "Mine", priority="high")
    assigned = admin.patch(f"/api/studio/overview/tasks/{theirs}", json={"assignee": "Sam"})
    assert assigned.is_success
    add(admin, "Later")
    urgent = add(admin, "Urgent", priority="medium")
    script.steps = ["I did nothing.", "I did nothing."]
    switch(admin)
    assert reach(admin, urgent, "stopped")
    assert "Work on this task: Urgent" in asked(script, 0)
    assert next(t for t in tasks(admin) if t["id"] == theirs)["auto"] is None


def test_off_by_default(
    admin: TestClient,
    game: Path,  # noqa: F811
    monkeypatch,
) -> None:
    ready(admin, monkeypatch)
    add(admin, "Door")
    time.sleep(0.3)
    assert tasks(admin)[0]["auto"] is None and tasks(admin)[0]["build"] is None
