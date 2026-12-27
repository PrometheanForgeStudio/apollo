"""Running the game, with a stand-in for Godot."""

import os
import re
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from pydantic_ai import ModelRetry

from prometheus.mcp_server import offered_tools
from prometheus.studio import game_tools, play
from prometheus.studio.tools import TOOLS
from prometheus.tooling import ToolContext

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
elif "--export-release" in args:
    name, target = args[args.index("--export-release") + 1 :]
    if name != "Nothing":
        open(target, "wb").write(b"BUILD")
elif "res://tests/run_tests.gd" in args:
    print("SCRIPT ERROR: a test failed")
    sys.exit(1)
else:
    print("running " + folder, flush=True)
    request = os.environ["APOLLO_SHOT_REQUEST"]
    inputs = os.environ["APOLLO_INPUT_REQUEST"]
    while True:
        if os.path.exists(inputs):
            print("input " + open(inputs).read(), flush=True)
            os.remove(inputs)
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
        "/api/studio/projects/new-game", json={"parent": str(tmp_path), "name": "Dungeon"}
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
    assert admin.get("/api/studio/overview").json()["last"]["tests"]["exit_code"] == 1


PRESETS = """[preset.0]

name="Mac OS"
platform="macOS"
export_path="../../elsewhere/Dungeon.zip"

[preset.0.options]

name="not a preset"

[preset.1]

name="Nothing"
platform="Linux"
export_path="export/nothing"

[preset.2]

name="No path"
platform="Web"
export_path=""
"""


def test_export_uses_the_games_presets(app, admin: TestClient, game: Path) -> None:
    (game / "export_presets.cfg").write_text(PRESETS, "utf-8")
    presets = admin.get("/api/studio/play").json()["presets"]
    assert [p["name"] for p in presets] == ["Mac OS", "Nothing", "No path"]
    for preset in ("Windows", "No path"):
        body = {"kind": "export", "preset": preset}
        assert admin.post("/api/studio/play", json=body).status_code == 400

    run(admin, kind="export", preset="Mac OS")
    state = wait(admin, lambda s: not s["busy"])
    output = Path(state["run"]["output"])
    # In Apollo's data folder, whatever folder the preset names.
    exports = app.state.settings.data_dir.resolve() / "studio" / "exports"
    assert output.resolve().is_relative_to(exports)
    assert output.name == "Dungeon.zip" and output.read_bytes() == b"BUILD"

    run(admin, kind="export", preset="Nothing")
    state = wait(admin, lambda s: not s["busy"])
    assert state["run"]["exit_code"] == 1 and state["run"]["output"] is None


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


event = game_tools.GameEvent


def context(app) -> SimpleNamespace:
    data = app.state.settings.data_dir.resolve()
    return SimpleNamespace(deps=ToolContext(app.state.db.engine, 1, "admin", data))


def test_an_agent_knows_designs_and_plays_the_game(app, admin: TestClient, game: Path) -> None:
    ctx = context(app)
    assert game_tools.write_design(ctx, "mechanics", "# Doors\n\nThey open.") == "Saved."
    game_tools.write_design(ctx, "brief", "A game about doors")
    with pytest.raises(ModelRetry):
        game_tools.write_design(ctx, "../outside", "no")
    page = admin.get("/api/studio/design/mechanics").json()["text"]
    assert "They open." in page
    assert "A game about doors" in game_tools.read_design(ctx)
    game_tools.plan_task(ctx, "Build the door", "From mechanics. It opens on click.")
    seen = game_tools.game_overview(ctx)
    assert [p["name"] for p in seen["design_pages"]] == ["mechanics"]
    assert "project.godot" in seen["files"] and not any("apollo/" in f for f in seen["files"])
    assert seen["tasks"][0]["detail"].startswith("From mechanics")

    with pytest.raises(ModelRetry):
        game_tools.game_input(ctx, [event(type="click", x=0.5, y=0.5)])  # not running
    game_tools.start_game(ctx)
    wait(admin, lambda s: "running " in s["log"])
    with pytest.raises(ModelRetry):
        game_tools.game_input(ctx, [event(type="click", x=2, y=0)])
    events = [event(type="key", key="Space"), event(type="wait", seconds=0)]
    seen = game_tools.game_input(ctx, events)
    assert seen[1].data == b"PNG"
    assert '"key": "Space"' in game_tools.game_log(ctx)["log"]
    assert game_tools.stop_game(ctx) == "Stopped."


def test_only_a_chat_can_start_the_game() -> None:
    offered = offered_tools(TOOLS, proposing=True)
    assert "game_input" in offered and "start_game" not in offered and "export_game" not in offered
    assert "game_overview" in offered_tools(TOOLS)
    assert "game_input" not in offered_tools(TOOLS)


def test_a_design_page_can_be_removed(admin: TestClient, game: Path) -> None:
    admin.put("/api/studio/design/art", json={"text": "Flat"})
    assert [p["name"] for p in admin.get("/api/studio/design").json()["pages"]] == ["art"]
    admin.put("/api/studio/design/art", json={"text": " "})
    assert admin.get("/api/studio/design").json()["pages"] == []


def test_a_new_web_game(admin: TestClient, tmp_path: Path) -> None:
    body = {"parent": str(tmp_path), "name": "Web", "engine": "threejs"}
    assert admin.post("/api/studio/projects/new-game", json=body).status_code == 200
    assert (tmp_path / "Web" / "src" / "main.js").is_file()
    state = admin.get("/api/studio/play").json()
    assert state["needs_install"] and state["has_tests"]
    assert [p["name"] for p in state["presets"]] == ["web"]
    assert admin.post("/api/studio/play", json={}).status_code == 400  # not installed yet


def test_unity_tests_and_build_profiles(
    admin: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    program = tmp_path / "fake-unity"
    program.write_text(
        f"#!{sys.executable}\nimport sys\nargs = sys.argv[1:]\nprint(' '.join(args))\n"
        "if '-build' in args:\n    open(args[args.index('-build') + 1], 'wb').write(b'B')\n",
        "utf-8",
    )
    program.chmod(0o755)
    monkeypatch.setenv("APOLLO_UNITY", str(program))
    folder = tmp_path / "unity-game"
    (folder / "ProjectSettings").mkdir(parents=True)
    (folder / "ProjectSettings" / "ProjectVersion.txt").write_text("m_EditorVersion: 6000.7.1f1\n")
    (folder / "Assets" / "Tests").mkdir(parents=True)
    (folder / "Assets" / "Settings" / "Build Profiles").mkdir(parents=True)
    (folder / "Assets" / "Settings" / "Build Profiles" / "Windows.asset").write_text("")
    opened = admin.post("/api/studio/projects/open", json={"path": str(folder)})
    assert opened.status_code == 200, opened.text
    state = admin.get("/api/studio/play").json()
    assert not state["runnable"] and state["has_tests"]
    assert admin.post("/api/studio/play", json={}).status_code == 400
    run(admin, kind="tests")
    log = wait(admin, lambda s: not s["busy"])["log"]
    assert "-runTests" in log and "-quit" not in log
    run(admin, kind="export", preset="Windows")
    state = wait(admin, lambda s: not s["busy"])
    assert state["run"]["output"].endswith("game.exe")


def test_unreal_compiles_then_tests(
    admin: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    binaries = tmp_path / "Engine" / "Binaries" / "Host"
    tools = tmp_path / "Engine" / "Build" / "BatchFiles" / play.HOST
    binaries.mkdir(parents=True)
    tools.mkdir(parents=True)
    uat = tools.parent / "RunUAT.sh"
    scripts = (binaries / "UnrealEditor", binaries / "UnrealEditor-Cmd", tools / "Build.sh", uat)
    for program in scripts:
        program.write_text('#!/bin/sh\necho "$(basename "$0") $@"\n', "utf-8")
        program.chmod(0o755)
    monkeypatch.setenv("APOLLO_UNREAL", str(binaries / "UnrealEditor"))
    body = {"parent": str(tmp_path), "name": "bad name", "engine": "unreal"}
    assert admin.post("/api/studio/projects/new-game", json=body).status_code == 400
    body["name"] = "Probe"
    assert admin.post("/api/studio/projects/new-game", json=body).status_code == 200
    assert (tmp_path / "Probe" / "Source" / "Probe" / "Probe.Build.cs").is_file()
    state = admin.get("/api/studio/play").json()
    assert state["has_tests"] and state["presets"][0]["name"] == play.HOST
    run(admin, kind="tests")
    log = wait(admin, lambda s: not s["busy"])["log"]
    assert log.index("Build.sh ProbeEditor") < log.index("UnrealEditor-Cmd ")
    # The game is played through a plugin built outside it, in Apollo's own folder.
    run(admin, kind="game")
    log = wait(admin, lambda s: not s["busy"])["log"]
    assert log.index("RunUAT.sh BuildPlugin") < log.index("-EnablePlugins=ApolloCapture")
    assert str(tmp_path / "Probe") not in re.search(r"-PLUGIN=(\S+)", log)[1]
    # A step that fails ends the run: what follows would run what was built before.
    (tools / "Build.sh").write_text("#!/bin/sh\nexit 1\n", "utf-8")
    run(admin, kind="tests")
    state = wait(admin, lambda s: not s["busy"])
    assert state["run"]["exit_code"] == 1 and "UnrealEditor-Cmd " not in state["log"]
