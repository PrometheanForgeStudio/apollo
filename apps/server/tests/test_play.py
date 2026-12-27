"""Running the game, with a stand-in for Godot."""

import os
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="the stand-in is a script")

FAKE = f"""#!{sys.executable}
import os, sys, time
args = sys.argv[1:]
if "--version" in args:
    print("4.7.stable")
    sys.exit(0)
folder = args[args.index("--path") + 1]
if "--import" in args:
    print(chr(27) + "[92mimported" + chr(27) + "[0m")
elif "res://tests/run_tests.gd" in args:
    print("SCRIPT ERROR: a test failed")
    sys.exit(1)
else:
    print("running " + folder, flush=True)
    request = os.environ["APOLLO_SHOT_REQUEST"]
    while True:
        if os.path.exists(request):
            target = open(request).read()
            os.remove(request)
            open(target, "wb").write(b"PNG")
        time.sleep(0.05)
"""


@pytest.fixture(autouse=True)
def godot(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    program = tmp_path / "fake-godot"
    program.write_text(FAKE, "utf-8")
    program.chmod(0o755)
    monkeypatch.setenv("APOLLO_GODOT", str(program))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    (tmp_path / ".gitconfig").write_text("[user]\n\tname = T\n\temail = t@e.invalid\n", "utf-8")


@pytest.fixture
def game(admin: TestClient, tmp_path: Path) -> Path:
    res = admin.post(
        "/api/studio/projects/new-godot", json={"parent": str(tmp_path), "name": "Dungeon"}
    )
    assert res.status_code == 200, res.text
    yield tmp_path / "Dungeon"
    admin.post("/api/studio/play/stop")


def wait(admin: TestClient, done) -> dict:
    deadline = time.monotonic() + 20
    while True:
        state = admin.get("/api/studio/play").json()
        if done(state):
            return state
        assert time.monotonic() < deadline, state
        time.sleep(0.05)


def run(admin: TestClient, **body) -> dict:
    res = admin.post("/api/studio/play", json=body)
    assert res.status_code == 200, res.text
    return res.json()


def test_run_picture_note_and_stop(admin: TestClient, game: Path) -> None:
    assert admin.post("/api/studio/play/shots").status_code == 400
    assert run(admin) == {"confirm": None}
    log = wait(admin, lambda s: "running " in s["log"])["log"]
    assert "imported" in log and chr(27) not in log
    assert admin.post("/api/studio/play", json={}).status_code == 400  # one at a time
    shot = admin.post("/api/studio/play/shots").json()["name"]
    assert admin.get(f"/api/studio/play/shots/{shot}").content == b"PNG"
    assert admin.get("/api/studio/play/shots/project.json").status_code == 404
    note = {"shot": shot, "x": 0.5, "y": 0.25, "text": "The door is missing"}
    made = admin.post("/api/studio/play/notes", json=note)
    assert made.status_code == 201, made.text
    tasks = admin.get("/api/studio/overview").json()["tasks"]
    assert tasks[0]["title"] == "The door is missing"
    assert tasks[0]["notes"][0]["shot"] == shot
    assert admin.post("/api/studio/play/stop").is_success
    state = wait(admin, lambda s: not s["busy"])
    assert state["run"]["exit_code"] is None and state["errors"] == 0


def test_tests_report_failure(admin: TestClient, game: Path) -> None:
    assert admin.post("/api/studio/play", json={"kind": "tests"}).status_code == 400
    (game / "tests").mkdir()
    (game / "tests" / "run_tests.gd").write_text("", "utf-8")
    run(admin, kind="tests")
    state = wait(admin, lambda s: not s["busy"])
    assert state["run"]["exit_code"] == 1 and state["errors"] == 1


def test_a_branch_runs_only_after_a_person_agrees(app, admin: TestClient, game: Path) -> None:
    task = admin.post("/api/studio/overview/tasks", json={"title": "Door"}).json()
    build = admin.post(f"/api/studio/overview/tasks/{task['id']}/build").json()["id"]
    copy = app.state.settings.data_dir.resolve() / "studio" / "worktrees" / build
    (copy / "door.gd").write_text("one\n", "utf-8")
    asked = run(admin, build=build)["confirm"]
    assert asked and not admin.get("/api/studio/play").json()["busy"]
    assert run(admin, build=build, confirm="0" * 64)["confirm"] == asked
    assert run(admin, build=build, confirm=asked) == {"confirm": None}
    wait(admin, lambda s: f"worktrees{os.sep}{build}" in s["log"])
    admin.post("/api/studio/play/stop")
    wait(admin, lambda s: not s["busy"])
    assert run(admin, build=build) == {"confirm": None}  # unchanged: not asked again
    admin.post("/api/studio/play/stop")
    wait(admin, lambda s: not s["busy"])
    (copy / "door.gd").write_text("two\n", "utf-8")
    assert run(admin, build=build)["confirm"] not in (None, asked)
