"""Running the game, with a stand-in for Godot."""

import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from pydantic_ai import ModelRetry

from muse_server import task_list
from prometheus.mcp_server import offered_tools
from prometheus.studio import builds, game_tools, play
from prometheus.studio.play import drive, engines, logs, results, sandbox, session
from prometheus.studio.play.engines import base as engine_base
from prometheus.studio.play.engines import godot as godot_engine
from prometheus.studio.play.engines.base import Engine
from prometheus.studio.play.engines.godot import Godot
from prometheus.studio.play.engines.unity import Unity
from prometheus.studio.play.engines.web import Web
from prometheus.studio.play.model import Run
from prometheus.studio.tools import TOOLS
from prometheus.tooling import ToolContext, preapproved

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="the stand-in is a script")


@pytest.fixture(autouse=True)
def no_sandbox(monkeypatch: pytest.MonkeyPatch) -> None:
    # The stand-in is a script that reads this checkout's Python, which a sandboxed run can't.
    monkeypatch.setenv("APOLLO_SANDBOX", "0")


FAKE = f"""#!{sys.executable}
import os, sys, time
args = sys.argv[1:]
if "--version" in args:
    print("4.7.stable")
    sys.exit(0)
# With no arguments it is the program of an exported build.
folder = args[args.index("--path") + 1] if args else "build"
if not args:
    print("playing the build", flush=True)
    if os.path.exists(__file__ + ".broken"):
        print("ERROR: the build is broken", flush=True)
    first = os.environ["APOLLO_FIRST_SHOT"]
    open(first, "wb").write(b"PNG")
if "--import" in args:
    print(chr(27) + "[92mimported" + chr(27) + "[0m")
elif "--export-release" in args:
    name, target = args[args.index("--export-release") + 1 :]
    if name == "Play":
        import plistlib, shutil

        program = target
        if sys.platform == "darwin":
            program = os.path.join(target, "Contents", "MacOS", "game")
            os.makedirs(os.path.dirname(program))
            with open(os.path.join(target, "Contents", "Info.plist"), "wb") as f:
                plistlib.dump({{"CFBundleExecutable": "game"}}, f)
        shutil.copy(__file__, program)
        if os.path.exists(os.path.join(folder, "broken")):
            open(program + ".broken", "w").close()
    elif name != "Nothing":
        open(target, "wb").write(b"BUILD")
elif args and args[-1].endswith("script.gd"):
    print("scripted")
elif "res://tests/simulate.gd" in args:
    print("[  50% ] first_scan_filesystem | Loading")
    print("[ DONE ] first_scan_filesystem")
    name = "HOME" if sys.platform == "darwin" else "XDG_DATA_HOME"
    saved = os.path.join(os.environ[name], "save")
    print("had save" if os.path.exists(saved) else "new player")
    open(saved, "w").write("x")
    print("runs " + os.environ.get("APOLLO_SIM_RUNS", ""))
elif "res://tests/run_tests.gd" in args:
    said = os.path.join(folder, "tests/checks.txt")
    if os.path.exists(said):
        printed = open(said).read()
        print(printed)
        sys.exit(0)  # as a test that only prints its criteria does
    print("SCRIPT ERROR: a test failed", flush=True)
    if open(os.path.join(folder, "tests/run_tests.gd")).read() == "hangs":
        time.sleep(60)
    # A real runner ends well when the script it tests never loaded.
    sys.exit(0 if open(os.path.join(folder, "tests/run_tests.gd")).read() else 1)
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
            open(target + ".json", "w").write('{{"fps": 60, "sounds": ["res://click.wav"]}}')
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


def test_script_errors_fail_tests_that_end_well(admin: TestClient, game: Path) -> None:
    (game / "tests").mkdir()
    (game / "tests" / "run_tests.gd").write_text("never loads", "utf-8")
    run(admin, kind="tests")
    state = wait(admin, lambda s: not s["busy"])
    assert state["run"]["exit_code"] == 1
    assert "script errors, so this run failed" in state["log"]


def test_a_script_error_does_not_leave_tests_hanging(
    admin: TestClient, game: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(drive, "QUIET_AFTER_ERROR", 1)
    (game / "tests").mkdir()
    (game / "tests" / "run_tests.gd").write_text("hangs", "utf-8")
    run(admin, kind="tests")
    state = wait(admin, lambda s: not s["busy"])
    assert state["run"]["exit_code"] == 1
    assert "nothing for 1 s after a script error" in state["log"]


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


HOST_PRESET = """[preset.0]
name="Play"
platform="%s"
export_path="%s"
"""


def test_the_exported_build_is_played(app, admin: TestClient, game: Path) -> None:
    mac = sys.platform == "darwin"
    platform, file = ("macOS", "game.app") if mac else ("Linux", "game.bin")
    (game / "export_presets.cfg").write_text(HOST_PRESET % (platform, file), "utf-8")
    body = {"kind": "build", "preset": "Play"}
    assert "Export 'Play' first" in admin.post("/api/studio/play", json=body).text

    run(admin, kind="export", preset="Play")
    output = Path(wait(admin, lambda s: not s["busy"])["run"]["output"])
    before = sorted(output.parent.rglob("*"))
    run(admin, **body)
    wait(admin, lambda s: "playing the build" in s["log"])
    assert admin.post("/api/studio/play/shots").status_code == 200
    # A copy loads Apollo's script; the export is as it was.
    built = app.state.settings.data_dir.resolve() / "studio" / "play" / "built"
    [override] = built.rglob("override.cfg")
    assert "godot_capture_node.gd" in override.read_text("utf-8")
    assert sorted(output.parent.rglob("*")) == before
    admin.post("/api/studio/play/stop")
    state = wait(admin, lambda s: not s["busy"])
    assert state["run"]["exit_code"] == 0 and "The build passed." in state["log"]
    last = admin.get("/api/studio/overview").json()["last"]["build"]
    assert last["exit_code"] == 0 and last["current"] is True

    # A build that prints an error fails, however it ends.
    (game / "broken").touch()
    run(admin, kind="export", preset="Play")
    wait(admin, lambda s: not s["busy"])
    ctx = context(app)
    game_tools.start_game(ctx, kind="build", preset="Play")
    wait(admin, lambda s: "the build is broken" in s["log"])
    assert game_tools.stop_game(ctx)["exit_code"] == 1

    # An export that fails leaves nothing to play, and another platform's build can't be.
    (game / "export_presets.cfg").write_text(HOST_PRESET % ("Web", "index.html"), "utf-8")
    assert "can't run a Web build" in admin.post("/api/studio/play", json=body).text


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
    game_tools.plan_task(ctx, "Build the door", "high", [], "From mechanics. It opens on click.")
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


def test_runs_keep_their_own_saves(app, admin: TestClient, game: Path, tmp_path: Path) -> None:
    ctx = context(app)
    (game / "tests").mkdir(exist_ok=True)
    (game / "tests" / "simulate.gd").write_text("extends SceneTree\n", "utf-8")
    log = game_tools.simulate_game(ctx, runs=7)["log"]
    assert "new player" in log and "runs 7" in log
    assert "first_scan_filesystem" not in log
    assert "had save" in game_tools.simulate_game(ctx)["log"]
    assert not (tmp_path / "save").exists()  # the person's own home
    game_tools.start_game(ctx, fresh=True)
    wait(admin, lambda s: "running " in s["log"])
    assert not (ctx.deps.data_dir / "studio" / "saves" / "Dungeon" / "save").exists()


def test_an_agent_watches_and_hears_the_game(app, admin: TestClient, game: Path) -> None:
    ctx = context(app)
    game_tools.start_game(ctx)
    wait(admin, lambda s: "running " in s["log"])
    seen = game_tools.game_watch(ctx, seconds=0.5, frames=2)
    assert len([s for s in seen if getattr(s, "data", None) == b"PNG"]) == 2
    assert any("res://click.wav" in s for s in seen if isinstance(s, str))
    game_tools.game_input(ctx, [event(type="speed", scale=0)])
    assert '"scale": 0' in game_tools.game_log(ctx)["log"]
    with pytest.raises(ModelRetry):
        game_tools.game_input(ctx, [event(type="speed", scale=9)])
    assert (game / "apollo" / ".gitignore").read_text("utf-8") == "shots/\n"


def test_tasks_and_pages_can_be_changed(app, admin: TestClient, game: Path) -> None:
    ctx = context(app)
    task = game_tools.plan_task(ctx, "Build the door", "medium", [])
    game_tools.update_task(ctx, task["id"], title="Build two doors", detail="Both open.")
    [seen] = game_tools.game_overview(ctx)["tasks"]
    changed = [seen[k] for k in ("title", "detail", "status")]
    assert changed == ["Build two doors", "Both open.", "todo"]
    game_tools.update_task(ctx, task["id"], remove=True)
    assert game_tools.game_overview(ctx)["tasks"] == []
    with pytest.raises(ModelRetry):
        game_tools.update_task(ctx, task["id"], remove=True)
    game_tools.write_design(ctx, "mechanics", "Doors open.\nKeys turn.")
    game_tools.edit_design(ctx, "mechanics", "open", "slide")
    assert game_tools.read_design(ctx, "mechanics") == "Doors slide.\nKeys turn."
    with pytest.raises(ModelRetry):
        game_tools.edit_design(ctx, "mechanics", "nothing", "x")


def test_a_person_can_let_agents_run_a_game(app, admin: TestClient, game: Path) -> None:
    by_name = {t.name: t for t in TOOLS}
    ctx = context(app).deps
    assert not preapproved(by_name["start_game"], ctx)
    res = admin.put("/api/studio/play/unattended", json={"on": True})
    assert res.status_code == 204, res.text
    assert admin.get("/api/studio/play").json()["unattended"] is True
    assert all(preapproved(by_name[n], ctx) for n in ("start_game", "simulate_game", "export_game"))
    # Installing runs other people's scripts, and writing is not running.
    assert not preapproved(by_name["install_packages"], ctx)
    assert not preapproved(by_name["write_design"], ctx)
    admin.put("/api/studio/play/unattended", json={"on": False})
    assert not preapproved(by_name["start_game"], ctx)


def test_a_closed_branch_leaves_the_games_own_tests(
    app, admin: TestClient, game: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ctx = context(app)
    (game / "tests").mkdir(exist_ok=True)
    (game / "tests" / "run_tests.gd").write_text("extends SceneTree\n", "utf-8")
    run(admin, kind="tests")
    wait(admin, lambda s: not s["busy"])
    # As if that run had been of a branch that is merged and gone by now.
    session._runs[ctx.deps.data_dir].build = "gone"
    gone = {"worktree": str(game / "no-such-copy")}
    monkeypatch.setattr(builds, "get", lambda *_: gone)
    assert game_tools.game_overview(ctx)["has_tests"]


def test_an_editor_script_changes_only_a_branch(app, admin: TestClient, game: Path) -> None:
    ctx = context(app)
    script = "extends SceneTree\n"
    with pytest.raises(ModelRetry, match="branch"):
        game_tools.run_editor_script(ctx, script, "")
    task = game_tools.plan_task(ctx, "Add a level", "medium", [])
    res = admin.post(f"/api/studio/overview/tasks/{task['id']}/build")
    assert res.status_code == 200, res.text
    [build] = [t["build"] for t in game_tools.game_overview(ctx)["tasks"]]
    result = game_tools.run_editor_script(ctx, script, build)
    assert result["kind"] == "script" and result["exit_code"] == 0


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


FAKE_UNITY = f"""#!{sys.executable}
import os, sys
args = sys.argv[1:]
print(" ".join(args))
if "-build" in args:
    open(args[args.index("-build") + 1], "wb").write(b"B")
if "-testResults" in args:
    open(args[args.index("-testResults") + 1], "w").write(
        '<test-run passed="1" failed="1"><test-case fullname="Doors.Open" result="Failed">'
        "<failure><message>stayed shut</message></failure></test-case></test-run>"
    )
    sys.exit(2)
for flag in ("-buildOSXUniversalPlayer", "-buildLinux64Player"):
    if flag in args:
        built = args[args.index(flag) + 1]
        if built.endswith(".app"):
            built = built + "/Contents/MacOS/Doors"
        os.makedirs(os.path.dirname(built), exist_ok=True)
        open(built, "w").write("#!{sys.executable}\\nimport os\\nprint('playing', flush=True)\\n")
        os.chmod(built, 0o755)
"""


def test_unity_tests_build_and_play(
    app, admin: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    program = tmp_path / "fake-unity"
    program.write_text(FAKE_UNITY, "utf-8")
    program.chmod(0o755)
    monkeypatch.setenv("APOLLO_UNITY", str(program))
    folder = tmp_path / "unity-game"
    settings = folder / "ProjectSettings"
    settings.mkdir(parents=True)
    (settings / "ProjectVersion.txt").write_text("m_EditorVersion: 6000.7.1f1\n")
    (settings / "ProjectSettings.asset").write_text("  companyName: Me\n")
    (folder / "Assets" / "Tests").mkdir(parents=True)
    opened = admin.post("/api/studio/projects/open", json={"path": str(folder)})
    assert opened.status_code == 200, opened.text
    state = admin.get("/api/studio/play").json()
    assert state["has_tests"] and len(state["presets"]) == 1  # for this machine

    run(admin, kind="tests")
    state = wait(admin, lambda s: not s["busy"])
    assert "-runTests" in state["log"] and "-quit" not in state["log"]
    assert "Doors.Open: stayed shut" in state["log"] and state["errors"]

    run(admin)
    log = wait(admin, lambda s: not s["busy"])["log"]
    assert "playing" in log, log
    data = app.state.settings.data_dir.resolve()
    [copy] = (data / "studio" / "unity").glob("*/project")
    assert (copy / "Assets" / "ApolloCapture" / "ApolloCapture.cs").is_file()
    assert "ApolloRuns" in (copy / "ProjectSettings" / "ProjectSettings.asset").read_text()
    # Nothing is added to the game, and its settings stay.
    assert not (folder / "Assets" / "ApolloCapture").exists()
    assert "companyName: Me" in (settings / "ProjectSettings.asset").read_text()

    profiles = folder / "Assets" / "Settings" / "Build Profiles"
    profiles.mkdir(parents=True)
    (profiles / "Windows.asset").write_text("")
    run(admin, kind="export", preset="Windows")
    state = wait(admin, lambda s: not s["busy"])
    assert state["run"]["output"].endswith("game.exe")


def test_unreal_compiles_then_tests(
    admin: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    binaries = tmp_path / "Engine" / "Binaries" / "Host"
    tools = tmp_path / "Engine" / "Build" / "BatchFiles" / engine_base.HOST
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
    assert state["has_tests"] and state["presets"][0]["name"] == engine_base.HOST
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


def test_a_result_names_the_code_it_ran(admin: TestClient, game: Path) -> None:
    before = builds.code(game)
    assert before and not before["uncommitted"]
    (game / "new.gd").write_text("extends Node\n", "utf-8")
    after = builds.code(game)
    assert after and after["uncommitted"] and after["tree"] != before["tree"]
    # Apollo's own files aren't the game's code, and the person's index is left as it was.
    (game / "apollo").mkdir(exist_ok=True)
    (game / "apollo" / "brief.md").write_text("A dungeon", "utf-8")
    assert builds.code(game)["tree"] == after["tree"]
    staged = subprocess.run(
        ["git", "diff", "--cached", "--name-only"], cwd=game, capture_output=True, check=True
    )
    assert not staged.stdout
    result = {"tests": {"exit_code": 0, "code": after}}
    assert play.compared(result, game)["tests"]["current"] is True
    (game / "new.gd").write_text("extends Node2D\n", "utf-8")
    assert play.compared(result, game)["tests"]["current"] is False
    assert play.compared({"tests": {"exit_code": 0}}, game)["tests"]["current"] is None


def test_a_task_keeps_its_acceptance_criteria(admin: TestClient, game: Path) -> None:
    task = admin.post(
        "/api/studio/overview/tasks",
        json={"title": "Jump", "criteria": ["No double jump", "  "]},
    ).json()
    assert task["criteria"] == ["No double jump"]
    path = f"/api/studio/overview/tasks/{task['id']}"
    assert admin.patch(path, json={"status": "doing"}).status_code == 204
    assert admin.get("/api/studio/overview").json()["tasks"][0]["criteria"] == ["No double jump"]
    assert admin.patch(path, json={"criteria": []}).status_code == 204
    found = admin.get("/api/studio/overview").json()["tasks"][0]
    assert found["criteria"] == [] and found["status"] == "doing"


def test_a_test_run_marks_each_criterion(admin: TestClient, app, game: Path) -> None:
    wanted = ["No double jump", "Jump clears a gap", "Coins are counted"]
    task = admin.post(
        "/api/studio/overview/tasks", json={"title": "Jump", "criteria": wanted}
    ).json()
    keys = [task_list.check_key(c) for c in wanted]
    # The stand-in runs the tests of the folder it is given; this one says what to print.
    (game / "tests").mkdir(exist_ok=True)
    (game / "tests" / "run_tests.gd").write_text("extends SceneTree\n", "utf-8")
    run_log = f"APOLLO-CHECK {keys[0]} ok\nAPOLLO-CHECK {keys[1]} fail\n"
    (game / "tests" / "checks.txt").write_text(run_log, "utf-8")
    build = admin.post(f"/api/studio/overview/tasks/{task['id']}/build").json()
    assert [c["key"] for c in build["checks"]] == keys
    assert {c["state"] for c in build["checks"]} == {"unchecked"}
    copy = app.state.settings.data_dir.resolve() / "studio" / "worktrees" / build["id"]
    (copy / "tests").mkdir(exist_ok=True)
    shutil.copytree(game / "tests", copy / "tests", dirs_exist_ok=True)

    def states() -> list[str]:
        found = admin.get(f"/api/studio/builds/{build['id']}").json()["checks"]
        return [c["state"] for c in found]

    def test_branch() -> None:
        ask = run(admin, kind="tests", build=build["id"])
        if ask["confirm"]:
            run(admin, kind="tests", build=build["id"], confirm=ask["confirm"])
        wait(admin, lambda s: not s["busy"])

    # The program ended well, but a printed "fail" fails the run. The "ok" beside it stands.
    test_branch()
    assert states() == ["passed", "failed", "unchecked"]
    ran = admin.get("/api/studio/play").json()
    assert ran["run"]["exit_code"] == 1 and "reported as failed" in ran["log"]
    assert builds._read(app.state.settings.data_dir.resolve())[0]["failed_tests"] == 1
    (copy / "tests" / "checks.txt").write_text(f"APOLLO-CHECK {keys[0]} ok\n", "utf-8")
    assert states() == ["unchecked"] * 3  # changed code, not tested yet
    test_branch()
    assert states() == ["passed", "unchecked", "unchecked"]


def test_an_ok_from_a_failed_run_is_not_a_pass(tmp_path: Path) -> None:
    log = tmp_path / "log.txt"
    log.write_text(
        "APOLLO-CHECK 0000000a ok\nLogTemp: Display: APOLLO-CHECK 0000000b fail\n"
        "APOLLO-CHECK 0000000b ok\nAPOLLO-CHECK [0000000c] ok\n",
        "utf-8",
    )
    check = Run("tests", "Dungeon", None, log, log, log)
    assert logs.checks(check, 0, True) == {"0000000a": "ok", "0000000b": "fail", "0000000c": "ok"}
    assert logs.checks(check, 0, False) == {"0000000b": "fail"}


def test_a_branch_keeps_its_test_result_after_the_game_is_tested(tmp_path: Path) -> None:
    project = SimpleNamespace(name="Dungeon")
    log = tmp_path / "studio" / "play" / "log.txt"
    log.parent.mkdir(parents=True)
    for build, code in (("abc", 1), (None, 0)):
        run = Run("tests", "Dungeon", build, log, log, log, exit_code=code)
        results.remember(run)
    assert play.branch_tests(tmp_path, project, "abc")["exit_code"] == 1
    assert list(play.last_results(tmp_path, project)) == ["tests"]


HOSTILE = """extends SceneTree
func _init():
	print("read ", FileAccess.open("SECRET", FileAccess.READ) != null)
	print("wrote ", FileAccess.open("res://../made", FileAccess.WRITE) != null)
	print("saved ", FileAccess.open("user://save", FileAccess.WRITE) != null)
	print("git ", FileAccess.open("res://.git", FileAccess.WRITE) != null)
	quit()
"""


@pytest.mark.skipif(
    sys.platform != "darwin" or not shutil.which("godot"), reason="needs Godot on macOS"
)
def test_a_branch_run_reaches_only_the_branch_and_its_saves(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("APOLLO_SANDBOX")
    copy, saves = tmp_path / "copy", tmp_path / "saves"
    (copy / "tests").mkdir(parents=True)
    saves.mkdir()
    (tmp_path / "secret").write_text("hidden")
    (copy / ".git").write_text("gitdir: elsewhere")
    (copy / "project.godot").write_text("config_version=5\n")
    script = HOSTILE.replace("SECRET", str(tmp_path / "secret"))
    (copy / godot_engine.TESTS).write_text(script)
    log = tmp_path / "log.txt"
    run = Run("tests", "Dungeon", "abc", log, log, log, saves=saves, folder=copy)
    engine = Godot(shutil.which("godot"))
    steps = engine.steps(run, copy, tmp_path)
    wrapped = sandbox.wrap(run, steps, tmp_path, engine, copy / "apollo" / "shots")
    assert wrapped
    drive.drive(run, engine, wrapped, True)
    out = log.read_text("utf-8", errors="replace")
    assert run.exit_code == 0, out
    for line in ("read false", "wrote false", "saved true", "git false"):
        assert line in out


@pytest.mark.skipif(sys.platform != "darwin", reason="the sandbox is macOS only")
def test_what_is_sandboxed_and_what_it_may_write(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("APOLLO_SANDBOX")
    game, saves, work = tmp_path / "game", tmp_path / "saves", tmp_path / "work"
    shots = game / "apollo" / "shots"
    for folder in (game, saves, work / "io"):
        folder.mkdir(parents=True)
    (game / godot_engine.PRESETS).write_text(
        '[preset.0]\nname="Web"\nplatform="Web"\n\n[preset.1]\nname="Phone"\nplatform="Android"\n'
    )
    godot = Godot("godot")

    def wrapped(kind: str, engine: Engine = godot, preset: str = "") -> list[str] | None:
        log, request = work / "log.txt", work / "io" / "shot-request"
        run = Run(kind, "g", None, log, request, request, saves=saves, folder=game)
        run.preset = preset
        steps = sandbox.wrap(run, [(["true"], 1)], tmp_path, engine, shots)
        return steps and steps[0][0]

    window = wrapped("game")
    assert window and "--window" in window
    written = [window[i + 1] for i, a in enumerate(window) if a == "--write"]
    # Never the folder that holds the log and the results.
    assert str(work / "io") in written and str(shots) in written and str(work) not in written
    for kind, preset in (("tests", ""), ("export", "Web")):
        assert (argv := wrapped(kind, preset=preset)) and "--window" not in argv
    assert wrapped("export", preset="Phone") is None
    web = Web("/usr/local/bin/node")
    assert wrapped("tests", web) and not wrapped("install", web) and not wrapped("game", web)
    assert wrapped("game", Unity("unity")) is None

    # A link in the game doesn't lead the game's writes out of it.
    shutil.rmtree(shots)
    shots.symlink_to(tmp_path)
    assert str(shots) not in wrapped("game")


@pytest.mark.parametrize(
    ("engine", "file", "text"),
    [
        ("bevy", "Cargo.toml", '[dependencies]\nbevy = "0.16"\n'),
        ("ebitengine", "go.mod", "require github.com/hajimehoshi/ebiten/v2 v2.8.0\n"),
        ("pygame", "requirements.txt", "pygame-ce\n"),
        ("love", "main.lua", ""),
        ("defold", "game.project", ""),
        ("roblox", "default.project.json", "{}"),
    ],
)
def test_the_command_line_engines_are_told_apart(
    tmp_path: Path, engine: str, file: str, text: str
) -> None:
    (tmp_path / file).write_text(text)
    assert engines.detect(tmp_path) == engine
    found = engines.of_folder(tmp_path)
    assert found.id == engine and not found.live and not found.has_tests(tmp_path)
    assert not engines.needs_install(tmp_path)
    for preset in found.presets(tmp_path):
        run = SimpleNamespace(kind="export", output=tmp_path / "out" / preset["file"])
        program = type(found)("tool")
        steps = program.steps(run, tmp_path, tmp_path)
        assert steps and all(argv and limit for argv, limit in steps)


def test_a_bevy_export_is_copied_to_where_apollo_says(tmp_path: Path) -> None:
    (tmp_path / "Cargo.toml").write_text('[package]\nname = "g"\n[dependencies]\nbevy = "0.20"\n')
    bevy = engines.of_folder(tmp_path)
    [preset] = bevy.presets(tmp_path)
    run = SimpleNamespace(kind="export", output=tmp_path / "out" / preset["file"])
    run.output.parent.mkdir()
    [_build, (copy, _)] = bevy.steps(run, tmp_path, tmp_path)
    built = tmp_path / "target" / "release" / preset["file"]
    built.parent.mkdir(parents=True)
    built.write_text("program")
    subprocess.run(copy, check=True)
    assert run.output.read_text() == "program"
