import json
import os
import shutil
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from conftest import add_user, user_id
from fastapi.testclient import TestClient
from pydantic_ai import ModelRetry, RunContext, RunUsage, Tool
from pydantic_ai.messages import ModelRequest, ModelResponse, ToolCallPart, ToolReturnPart
from pydantic_ai.models.test import TestModel
from test_mcp_server import names, rpc, token

from hephaestus_server import asset_runs, commands, workflows
from hephaestus_server.run_log import parse_progress
from hephaestus_server.runs import RunStore
from muse_studio import agent_ui, assets
from muse_studio.projects import ProjectStore
from prometheus import catalog
from prometheus.assistant import chat, skill_jobs
from prometheus.features import studio
from prometheus.mcp_server import offered_tools, temporary_token
from prometheus.studio import agent_commands
from prometheus.studio.tools import TOOLS, library
from prometheus.studio.tools import skills as skill_tools
from prometheus.tooling import ToolContext


@pytest.fixture(autouse=True)
def scratch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A library and game repository of their own: never the person's."""
    repo = tmp_path / "game"
    (repo / "docs").mkdir(parents=True)
    (repo / "docs" / "note.md").write_text("hello")
    (repo / "secret.txt").write_text("no")
    monkeypatch.setenv("STUDIO_REPO_ROOT", str(repo))
    monkeypatch.setenv("APOLLO_LIBRARY", str(tmp_path / "library"))
    return repo


def finished(admin: TestClient, run_id: str) -> dict:
    for _ in range(300):
        run = admin.get(f"/api/studio/runs/{run_id}").json()["run"]
        if run["status"] not in ("queued", "running"):
            return run
        time.sleep(0.2)
    raise AssertionError("the run didn't finish")


def new_asset(admin: TestClient, name: str = "Oak crate") -> str:
    res = admin.post("/api/studio/assets", json={"name": name, "brief": "a crate"})
    assert res.status_code == 201, res.text
    return res.json()["id"]


def test_signed_out_and_plain_users_get_nothing(anon: TestClient) -> None:
    assert anon.get("/api/studio/assets").status_code == 401


def test_only_admins(admin: TestClient) -> None:
    assert add_user(admin).get("/api/studio/assets").status_code == 403


def test_asset_library(admin: TestClient, tmp_path: Path) -> None:
    asset_id = new_asset(admin)
    listed = admin.get("/api/studio/assets").json()
    assert listed["library"] == str(tmp_path / "library")
    assert [a["id"] for a in listed["assets"]] == [asset_id]
    assert admin.get(f"/api/studio/assets/{asset_id}").json()["versions"] == []
    assert admin.get("/api/studio/reviews").json() == {"pending": []}
    assert admin.delete(f"/api/studio/assets/{asset_id}").status_code == 204
    assert admin.get("/api/studio/assets").json()["assets"] == []


def test_refusals_say_why(admin: TestClient) -> None:
    res = admin.get("/api/studio/assets/nothing-here")
    assert res.status_code == 400 and res.json()["detail"]
    assert admin.post("/api/studio/assets", json={"name": "--yes"}).status_code == 400
    res = admin.post("/api/studio/assets/x/export", json={"to": "relative/folder"})
    assert res.status_code == 400


def test_plan_runs_nothing(admin: TestClient) -> None:
    ids = [p["id"] for p in admin.get("/api/studio/pipelines").json()]
    assert "prop-3d" in ids
    res = admin.post("/api/studio/plan", json={"pipeline": "prop-3d", "params": {}})
    assert res.status_code == 200 and "ok" in res.json()
    assert admin.get("/api/studio/runs").json() == []


def test_past_time_leaves_out_waiting_for_a_person(tmp_path: Path) -> None:
    library = tmp_path / "library"
    project = SimpleNamespace(library=library)

    def version(number: int, status: str, seconds: list[float], pipeline: str = "gated") -> None:
        folder = library / "crate" / f"v{number:04d}"
        folder.mkdir(parents=True)
        # An hour from start to end: the run sat at its approval.
        record = {
            "pipeline": pipeline,
            "status": status,
            "started_at": "2026-01-01T10:00:00+00:00",
            "ended_at": "2026-01-01T11:00:00+00:00",
            "stages": {str(i): {"seconds": s} for i, s in enumerate(seconds)},
        }
        (folder / "version.json").write_text(json.dumps(record), "utf-8")

    version(1, "completed", [60, 120])
    version(2, "completed", [60, 240])
    version(3, "awaiting-approval", [60])
    version(4, "failed", [60])
    version(5, "completed", [6000], pipeline="other")
    assert assets.past_minutes(project, "gated") is None
    version(6, "completed", [60, 360])
    assert assets.past_minutes(project, "gated") == {
        "runs": 3,
        "typical": 5.0,
        "shortest": 3.0,
        "longest": 7.0,
    }


def test_command_run_log_and_history(admin: TestClient) -> None:
    res = admin.post("/api/studio/runs", json={"command": ["asset", "list"], "values": {}})
    assert res.status_code == 200, res.text
    run = finished(admin, res.json()["id"])
    assert run["status"] == "completed" and run["exit_code"] == 0
    with admin.stream("GET", f"/api/studio/runs/{run['id']}/log") as stream:
        text = "".join(stream.iter_text())
    assert "No assets in" in text and "event: status" in text
    assert admin.post("/api/studio/runs", json={"command": ["rm"]}).status_code == 400
    assert admin.post(f"/api/studio/runs/{run['id']}/cancel").status_code == 409


def test_approvals_cannot_go_through_the_command_runner(admin: TestClient) -> None:
    for command, values in (
        (["component", "accept"], {"id": "hunyuan3d", "country": "US", "yes": True}),
        (["addon", "add"], {"source": "https://example.invalid/x@" + "0" * 40, "yes": True}),
        (["asset", "approve"], {"id": "a", "version": "v0001", "stage": "change", "approve": True}),
    ):
        res = admin.post("/api/studio/runs", json={"command": command, "values": values})
        assert res.status_code == 400 and "A person" in res.json()["detail"], res.text
    assert admin.get("/api/studio/runs").json() == []


def test_files_stay_inside_their_folders(admin: TestClient, scratch: Path) -> None:
    names = [e["name"] for e in admin.get("/api/studio/files", params={"dir": "docs"}).json()]
    assert names == ["note.md"]
    ok = admin.get("/api/studio/file", params={"path": "docs/note.md"})
    assert ok.text == "hello" and "sandbox" in ok.headers["content-security-policy"]
    (scratch / "docs" / "link.txt").symlink_to(scratch / "secret.txt")
    for path in ("secret.txt", "docs/../secret.txt", "docs/link.txt", "/etc/passwd"):
        assert admin.get("/api/studio/file", params={"path": path}).status_code == 404, path


def open_folder(admin: TestClient, folder: Path) -> dict:
    res = admin.post("/api/studio/projects/open", json={"path": str(folder)})
    assert res.status_code == 200, res.text
    return res.json()


def test_a_folder_is_a_project(admin: TestClient, tmp_path: Path) -> None:
    game = tmp_path / "My Game"
    game.mkdir()
    project = open_folder(admin, game)
    home = game / "apollo"
    assert project["title"] == "My Game" and project["folder"] == str(game)
    assert project["library"] == str(home / "assets")
    assert (home / ".gdignore").is_file() and (home / "project.json").is_file()
    asset_id = new_asset(admin)
    assert (home / "assets" / asset_id / "asset.json").is_file()
    # Opening it again, or its own apollo folder, is the same project.
    assert open_folder(admin, game)["name"] == project["name"]
    assert open_folder(admin, home)["name"] == project["name"]
    names = [p["name"] for p in admin.get("/api/studio/projects").json()["projects"]]
    assert names == [project["name"], "default"]
    res = admin.put("/api/studio/uploads", params={"name": "a.png"}, content=b"x")
    assert Path(res.json()["path"]).parent == home / "uploads"


def test_two_tabs_two_projects(admin: TestClient, tmp_path: Path) -> None:
    for name in ("one", "two"):
        (tmp_path / name).mkdir()
    one = open_folder(admin, tmp_path / "one")
    asset_id = new_asset(admin)
    two = open_folder(admin, tmp_path / "two")

    def listed(params: dict) -> list[str]:
        return [a["id"] for a in admin.get("/api/studio/assets", params=params).json()["assets"]]

    assert listed({"project": one["name"]}) == [asset_id]
    assert listed({"project": two["name"]}) == listed({}) == []
    assert admin.get("/api/studio/assets", params={"project": "gone"}).status_code == 400


def test_someone_elses_apollo_folder_is_left_alone(admin: TestClient, tmp_path: Path) -> None:
    source = tmp_path / "work" / "apollo"
    source.mkdir(parents=True)
    (source / "README.md").write_text("not a project")
    res = admin.post("/api/studio/projects/open", json={"path": str(tmp_path / "work")})
    assert res.status_code == 400
    assert [p.name for p in source.iterdir()] == ["README.md"]
    for path in (str(tmp_path / "missing"), "relative"):
        res = admin.post("/api/studio/projects/open", json={"path": path})
        assert res.status_code == 400, path
    assert admin.delete("/api/studio/projects/default").status_code == 400


def test_browsing_lists_folders_only(admin: TestClient, scratch: Path) -> None:
    (scratch / ".hidden").mkdir()
    found = admin.get("/api/studio/folders", params={"path": str(scratch)}).json()
    assert [f["name"] for f in found["folders"]] == ["docs"]
    assert found["is_project"] is False and found["parent"] == str(scratch.parent)


def test_an_old_library_is_copied_in(admin: TestClient, tmp_path: Path) -> None:
    asset_id = new_asset(admin)
    old = tmp_path / "library"
    game = tmp_path / "new"
    game.mkdir()
    open_folder(admin, game)
    body = {"path": str(old)}
    res = admin.post("/api/studio/projects/import", json=body)
    assert res.json() == {"copied": [asset_id], "skipped": []}
    assert (old / asset_id / "asset.json").is_file()
    assert [a["id"] for a in admin.get("/api/studio/assets").json()["assets"]] == [asset_id]
    res = admin.post("/api/studio/projects/import", json=body)
    assert res.json() == {"copied": [], "skipped": [asset_id]}


def test_import_searches_subfolders(admin: TestClient, tmp_path: Path) -> None:
    asset_id = new_asset(admin)
    source = tmp_path / "packs"
    nested = source / "a" / "b"
    nested.mkdir(parents=True)
    shutil.copytree(tmp_path / "library" / asset_id, nested / asset_id)
    shutil.copytree(tmp_path / "library" / asset_id, source / ".cache" / "hidden")
    (source / "other").mkdir()
    (source / "other" / "asset.json").write_text('{"name": "not ours"}')
    game = tmp_path / "new"
    game.mkdir()
    open_folder(admin, game)
    res = admin.post("/api/studio/projects/import", json={"path": str(source)})
    assert res.json() == {"copied": [asset_id], "skipped": []}
    # The project's own library is not a source, even inside the chosen folder.
    res = admin.post("/api/studio/projects/import", json={"path": str(game)})
    assert res.status_code == 400


def test_entries_saved_before_folders_still_work(app, admin: TestClient, tmp_path: Path) -> None:
    store = app.state.settings.data_dir / "studio" / "projects.json"
    store.parent.mkdir(parents=True, exist_ok=True)
    old = {"repo_root": str(tmp_path), "library": str(tmp_path / "old-lib")}
    store.write_text(json.dumps({"active": "old", "projects": {"old": old}}))
    assert admin.get("/api/studio/assets").json()["library"] == str(tmp_path / "old-lib")


def test_upload(admin: TestClient) -> None:
    res = admin.put("/api/studio/uploads", params={"name": "a.exe"}, content=b"x")
    assert res.status_code == 400


def test_form_values_become_arguments() -> None:
    option = {
        "dest": "name",
        "flag": "--name",
        "positional": False,
        "kind": "text",
        "default": None,
        "choices": None,
        "required": True,
        "nargs": None,
        "integer": False,
    }
    command = {"path": ["a", "b"], "options": [option]}
    assert commands.build_args(command, {"name": "--yes"}) == ["a", "b", "--name=--yes"]
    with pytest.raises(commands.CommandError):
        commands.build_args(command, {})
    with pytest.raises(commands.CommandError):
        commands.build_args({"path": ["a"], "options": [option | {"positional": True}]},
                            {"name": "-rf"})  # fmt: skip


def test_an_agent_runs_commands_but_not_a_persons_decisions(app, admin: TestClient) -> None:
    ctx = SimpleNamespace(
        deps=ToolContext(app.state.db.engine, 1, "admin", app.state.settings.data_dir)
    )
    by_name = {t.name: t for t in TOOLS}
    assert by_name["run_command"].requires_approval
    list_commands = by_name["list_commands"].function
    run_command = by_name["run_command"].function

    listed = {c["name"] for c in list_commands(ctx)}
    assert "manifest list" in listed and not listed & set(agent_commands.NOT_FOR_AGENTS)
    # Every name in the list of exceptions is still a command.
    project = ProjectStore(app.state.settings.data_dir).active()
    for name in agent_commands.NOT_FOR_AGENTS:
        commands.find(commands.tree(project), name.split())
        with pytest.raises(ModelRetry):
            run_command(ctx, name, {})
    assert list_commands(ctx, "polyhaven search")["values"]
    with pytest.raises(ModelRetry, match="takes no nonsense"):
        run_command(ctx, "manifest list", {"nonsense": "1"})

    run = run_command(ctx, "manifest list")
    assert run["run_id"] in [r["id"] for r in admin.get("/api/studio/runs").json()]


def test_ids_cannot_be_options() -> None:
    for value in ("--yes", "../x", ""):
        with pytest.raises(ValueError):
            assets.check(assets.ASSET_ID, value, "asset id")


def test_progress() -> None:
    bar = "Pixal3D:  50%|#####     | 6/12 [00:10<00:12]"
    assert parse_progress(bar)["fraction"] == 0.5
    assert parse_progress("PHASE [2/5]")["fraction"] == 0.4
    assert parse_progress("nothing here") is None


def test_run_export_and_resume_are_recorded(admin: TestClient, tmp_path: Path) -> None:
    asset_id = new_asset(admin)
    # A source that doesn't exist: the run fails fast, without needing Blender.
    body = {"pipeline": "prop-3d", "params": {"source": "import", "path": str(tmp_path / "no.glb")}}
    res = admin.post(f"/api/studio/assets/{asset_id}/run", json=body)
    assert res.status_code == 200, res.text
    assert finished(admin, res.json()["id"])["status"] in ("completed", "failed")
    to = {"to": str(tmp_path / "out")}
    assert admin.post(f"/api/studio/assets/{asset_id}/export", json=to).status_code == 400
    res = admin.post(f"/api/studio/assets/{asset_id}/roblox", json=to)
    assert res.status_code == 400 and "No exported version" in res.text
    bad = {**to, "height_studs": 9999}
    assert admin.post(f"/api/studio/assets/{asset_id}/roblox", json=bad).status_code == 422
    actions = [e["action"] for e in admin.get("/api/audit").json()]
    assert "studio.asset.run" in actions and "studio.asset.create" in actions


def test_a_workflow_run_from_the_web_is_held_to_the_project(
    admin: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    started: list[list[str]] = []
    monkeypatch.setattr(
        RunStore, "start", lambda self, project, args, command: started.append(args) or {"id": "x"}
    )
    asset_id = new_asset(admin)
    body = {"pipeline": "workflow-toy", "from_version": "v0001", "node": "source"}
    assert admin.post(f"/api/studio/assets/{asset_id}/run", json=body).status_code == 200
    assert admin.post(f"/api/studio/assets/{asset_id}/resume", json={"version": "v0001"}).is_success
    run, resume = started
    assert "--node=source" in run
    for args in (run, resume):
        assert any(a.startswith("--files-under=") for a in args)
    bad = {**body, "node": "--allow-remote"}
    assert admin.post(f"/api/studio/assets/{asset_id}/run", json=bad).status_code == 400
    res = admin.post(f"/api/studio/assets/{asset_id}/forget", json={"stage": "source"})
    assert res.is_success, res.text
    assert "studio.asset.forget" in [e["action"] for e in admin.get("/api/audit").json()]


def test_every_workflow_template_is_a_graph_that_runs(admin):
    listed = admin.get("/api/studio/workflow-templates").json()["templates"]
    assert {"prop-3d", "prop-3d-picture", "sfx-prompt"} <= {t["id"] for t in listed}
    for template in listed:
        made = admin.get(f"/api/studio/workflow-templates/{template['id']}")
        assert made.status_code == 200, made.text
        graph = made.json()["workflow"]
        assert graph["label"] == template["title"]
        body = {"workflow": graph}
        assert admin.post("/api/studio/workflow-check", json=body).json() == {"problem": None}
    assert admin.get("/api/studio/workflow-templates/nothing").status_code >= 400


def test_an_assets_workflow_is_its_own_until_saved_as_standard(
    admin: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    started: list[list[str]] = []
    monkeypatch.setattr(
        RunStore, "start", lambda self, project, args, command: started.append(args) or {"id": "x"}
    )
    asset_id = new_asset(admin)
    url = f"/api/studio/assets/{asset_id}/workflow"
    assert admin.get(url).status_code >= 400  # never run, nothing saved
    assert admin.post(f"{url}/run", json={}).status_code == 400
    graph = admin.get("/api/studio/workflow-templates/sfx").json()["workflow"]
    saved = admin.put(url, json={"workflow": graph})
    assert saved.status_code == 200, saved.text
    assert saved.json()["workflow"]["id"] == asset_id
    assert admin.get(url).json()["revision"] == saved.json()["revision"]
    assert admin.put(url, json={"workflow": graph}).status_code == 409
    assert admin.get(url).json()["workflow"]["nodes"] == graph["nodes"]
    assert admin.get("/api/studio/workflows").json() == {"workflows": []}
    assert admin.post(f"{url}/run", json={"inputs": {}}).status_code == 200
    assert any(a.startswith("--files-under=") for a in started[0])
    assert "--allow-remote" not in started[0]
    missing = {"workflow": graph}
    assert admin.put("/api/studio/assets/nothing-000000/workflow", json=missing).status_code >= 400
    # CI has no ffmpeg: any file stands for it, since planning runs nothing
    monkeypatch.setenv("APOLLO_FFMPEG", sys.executable)
    plan = admin.post("/api/studio/workflow-plan", json={"workflow": graph}).json()
    assert plan["ok"] and plan["plan"]


def test_only_a_person_approves_a_build_step():
    from hephaestus_server import commands

    assert all(commands.person_only(s) for s in ("change", "download", "build", "build-12"))
    assert not any(commands.person_only(s) for s in ("rebuild", "build-a", "validate"))


def test_a_versions_workflow_is_asked_of_the_pipeline(admin, monkeypatch):
    asked: list = []
    monkeypatch.setattr(
        asset_runs,
        "run_json",
        lambda project, *args: asked.append(args) or {"workflow": {"nodes": []}},
    )
    res = admin.get("/api/studio/assets/chair-1a2b3c/versions/v0001/workflow")
    assert res.json() == {"workflow": {"nodes": []}}
    assert asked == [("asset", "workflow", "chair-1a2b3c", "v0001")]
    bad = admin.get("/api/studio/assets/chair-1a2b3c/versions/--json/workflow")
    assert bad.status_code == 400


def test_a_projects_workflows_are_kept_checked_and_run(
    admin: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    graph = {
        "schema": "apollo.workflow/1",
        "id": "tidy",
        "nodes": [{"id": "source", "type": "file.mesh", "params": {}}],
        "edges": [],
    }
    res = admin.put("/api/studio/workflows/tidy", json={"workflow": graph, "new": True})
    assert res.is_success, res.text
    assert "path is required" in res.json()["problem"]  # a draft is kept, and says what it lacks
    assert (
        admin.put("/api/studio/workflows/tidy", json={"workflow": graph, "new": True}).status_code
        == 400
    )
    assert [w["id"] for w in admin.get("/api/studio/workflows").json()["workflows"]] == ["tidy"]
    graph["nodes"][0]["params"] = {"path": {"input": "model"}}
    graph["inputs"] = {"model": {}}
    url = "/api/studio/workflows/tidy"
    revision = admin.get(url).json()["revision"]
    assert admin.put(url, json={"workflow": graph}).status_code == 409  # not read first
    res = admin.put(url, json={"workflow": graph, "revision": revision})
    assert res.json()["problem"] is None
    # Someone else has saved since `revision` was read: theirs is kept.
    late = admin.put(url, json={"workflow": graph | {"label": "Late"}, "revision": revision})
    assert late.status_code == 409
    assert "label" not in admin.get(url).json()["workflow"]
    assert admin.get(url).json()["revision"] == res.json()["revision"]
    assert "file.mesh" in admin.get("/api/studio/workflow-types").json()["types"]
    template = admin.get("/api/studio/workflow-templates/prop-3d").json()["workflow"]
    assert template["nodes"]
    for bad in ("Tidy", "-x", "a" * 60):
        put = admin.put(f"/api/studio/workflows/{bad}", json={"workflow": graph})
        assert put.status_code == 400
    started: list[list[str]] = []
    monkeypatch.setattr(
        RunStore, "start", lambda self, project, args, command: started.append(args) or {"id": "x"}
    )
    body = {"asset_id": new_asset(admin), "inputs": {"model": "a.glb"}}
    assert admin.post("/api/studio/workflows/tidy/run", json=body).is_success
    assert "--param=model=a.glb" in started[0]
    assert any(a.startswith("--workflow=") for a in started[0])
    assert any(a.startswith("--files-under=") for a in started[0])
    assert admin.delete("/api/studio/workflows/tidy").is_success
    assert admin.get("/api/studio/workflows/tidy").status_code == 400


def test_agent_tools_change_part_of_a_workflow(
    app, admin: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    by_name = {t.name: t for t in TOOLS}
    for name in ("edit_workflow", "save_workflow", "run_workflow"):
        assert by_name[name].requires_approval
    ctx = SimpleNamespace(
        deps=ToolContext(app.state.db.engine, 1, "admin", app.state.settings.data_dir)
    )
    graph = {
        "schema": "apollo.workflow/1",
        "inputs": {"model": {}},
        "nodes": [
            {"id": "a", "type": "file.mesh", "params": {}, "position": {"x": 1, "y": 2}},
            {"id": "b", "type": "file.mesh", "params": {}},
        ],
        "edges": [{"source": "a", "sourcePort": "mesh", "target": "b", "targetPort": "mesh"}],
    }
    monkeypatch.setattr(workflows, "problem", lambda project, data: None)
    by_name["save_workflow"].function(ctx, graph, workflow_id="tidy", new=True)
    changed = {"id": "a", "type": "file.mesh", "params": {"path": {"input": "model"}}}
    by_name["edit_workflow"].function(
        ctx, workflow_id="tidy", nodes=[changed], remove_nodes=["b"], label="Tidy up"
    )
    saved = by_name["read_workflow"].function(ctx, workflow_id="tidy")["workflow"]
    assert saved["nodes"] == [changed | {"position": {"x": 1, "y": 2}}]
    assert saved["edges"] == [] and saved["label"] == "Tidy up"
    # Writing a whole graph over a saved one takes the revision that was read.
    for stale in ("", "0" * 64):
        with pytest.raises(ModelRetry):
            by_name["save_workflow"].function(ctx, graph, workflow_id="tidy", revision=stale)
    read = by_name["read_workflow"].function(ctx, workflow_id="tidy")
    by_name["save_workflow"].function(
        ctx, read["workflow"], workflow_id="tidy", revision=read["revision"]
    )
    for wrong in ({}, {"workflow_id": "tidy", "asset_id": "x"}):
        with pytest.raises(ModelRetry):
            by_name["read_workflow"].function(ctx, **wrong)
    assert admin.delete("/api/studio/workflows/tidy").is_success


def test_tools_that_change_things_need_approval_and_work(app, admin: TestClient) -> None:
    by_name = {t.name: t for t in TOOLS}
    changing = {n for n, t in by_name.items() if t.requires_approval}
    proposing = {
        "create_asset",
        "open_blender",
        "get_market_model",
        "add_note",
        "reply_to_note",
        "add_finishes",
        "duplicate_model",
        "import_project_model",
        "export_model",
        "project_photo",
        "propose_run",
        "log_asset",
        "update_asset",
        "make_variations",
        "create_batch",
        "write_design",
        "edit_design",
        "plan_task",
        "update_task",
    }
    # Running a pipeline or the game and publishing are never offered outside the chat.
    chat_only = {"run_pipeline", "publish_asset", "start_game", "simulate_game", "export_game"}
    chat_only |= {"run_command", "edit_workflow", "save_workflow", "run_workflow", "create_action"}
    chat_only |= {"install_packages", "run_editor_script", "get_polyhaven"}
    assert changing == proposing | chat_only
    assert {n for n, t in by_name.items() if (t.metadata or {}).get("proposes")} == proposing | {
        "run_build_script",  # no card: see test_a_build_script_needs_no_card
        "game_input",  # no card: the game it plays was started with one
        "stop_game",
    }
    context = ToolContext(app.state.db.engine, 1, "admin", app.state.settings.data_dir)
    ctx = SimpleNamespace(deps=context)
    record = by_name["create_asset"].function(ctx, "Barrel")
    assert by_name["list_assets"].function(ctx)["assets"][0]["id"] == record["id"]
    assert "studio.asset.create.assistant" in [e["action"] for e in admin.get("/api/audit").json()]


def test_approving_the_last_gate_carries_the_run_on(
    admin: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    gates = [{"stage_id": "validate", "state": "pending"}]
    record = {"status": "awaiting-approval", "approvals": gates}
    resumed: list[str] = []

    def decide(*_: object) -> dict:
        gates[0]["state"] = "approved"
        return {"ok": True}

    monkeypatch.setattr(assets, "decide", decide)
    monkeypatch.setattr(asset_runs, "show", lambda *_: record)
    monkeypatch.setattr(asset_runs, "resume", lambda *args: resumed.append(args[-1]) or {"id": "r"})
    body = {"version": "v0001", "stage": "validate", "approve": True}
    assert admin.post("/api/studio/assets/a/decide", json=body).json()["run"] == {"id": "r"}
    assert resumed == ["v0001"]
    # A rejection starts nothing.
    admin.post("/api/studio/assets/a/decide", json=body | {"approve": False})
    assert resumed == ["v0001"]


def test_a_pipeline_reports_its_own_progress(tmp_path: Path) -> None:
    runs = RunStore(tmp_path)
    run = {"id": "a" * 32, "status": "running", "command": ["asset", "run"]}
    runs.dir(run["id"]).mkdir(parents=True)
    runs.log_path(run["id"]).write_text("retrying source (1/2)")
    assert runs.with_progress(run)["progress"] is None  # its log only names stages
    (runs.dir(run["id"]) / "progress.json").write_text('{"fraction": 0.5, "label": "Stage 1"}')
    assert runs.with_progress(run)["progress"] == {
        "fraction": 0.5,
        "label": "Stage 1",
        "remaining": None,
    }
    assert "progress" not in run


def dead_run(tmp_path: Path, command: list[str], args: list[str]) -> tuple[RunStore, str]:
    """A run on record as running, whose process is gone."""
    runs = RunStore(tmp_path)
    run = runs._record("default", args, command)
    run.update(status="running", pid=2**22 + 12345)
    runs._write(run)
    return runs, run["id"]


def test_an_interrupted_asset_run_is_queued_again_once(tmp_path: Path) -> None:
    runs, run_id = dead_run(tmp_path, ["asset", "run"], ["asset", "run", "a", "--pipeline=p"])
    (runs.dir(run_id) / "version").write_text("v0002")
    run = runs.get(run_id)
    assert run["status"] == "lost"
    again = runs.get(run["recovered_by"])
    assert again["status"] == "queued"
    assert again["args"] == ["asset", "resume", "a", "v0002"]
    again.update(status="running", pid=2**22 + 12346)
    runs._write(again)
    assert "recovered_by" not in runs.get(again["id"])  # once only


@pytest.mark.parametrize(
    "args", [["asset", "run", "a", "--allow-remote"], ["asset", "run", "a", "--pipeline=p"]]
)
def test_what_is_not_taken_up_again(tmp_path: Path, args: list[str]) -> None:
    runs, run_id = dead_run(tmp_path, ["asset", "run"], args)
    if "--allow-remote" in args:  # paid: a person decides. Without a version: nothing to continue
        (runs.dir(run_id) / "version").write_text("v0001")
    assert "recovered_by" not in runs.get(run_id)
    assert len(runs.all()) == 1


def test_a_reused_pid_is_not_a_live_job(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    runs, run_id = dead_run(tmp_path, ["validate"], ["validate"])
    # This test process stands in for whatever was given the job's old pid.
    record = runs.dir(run_id) / "record.json"
    record.write_text(record.read_text().replace(str(2**22 + 12345), str(os.getpid())))
    beat = runs.dir(run_id) / "alive"
    beat.touch()
    assert runs.get(run_id)["status"] == "running"
    os.utime(beat, (0, 0))
    assert runs.get(run_id)["status"] == "running"  # watched first
    monkeypatch.setattr("hephaestus_server.liveness.QUIET", 0)
    run = runs.get(run_id)
    assert run["status"] == "lost"


def test_publishing_puts_the_asset_in_the_game(admin: TestClient, tmp_path: Path) -> None:
    game = tmp_path / "game-with-assets"
    game.mkdir()
    project = open_folder(admin, game)
    assert project["assets_dir"] == "assets"
    asset_id = new_asset(admin)
    exported = game / "apollo" / "assets" / asset_id / "exports" / "godot" / "v0001" / "oak-crate"
    record = game / "apollo" / "assets" / asset_id / "asset.json"
    exported.mkdir(parents=True)
    (exported / "oak-crate.glb").write_bytes(b"glb")
    record.write_text(json.dumps(json.loads(record.read_text()) | {"versions": ["v0001"]}))
    assert not (game / "assets").exists()
    res = admin.post(f"/api/studio/assets/{asset_id}/publish", json={"version": "v0001"})
    assert res.status_code == 200, res.text
    assert (game / "assets" / "props" / "oak-crate" / "oak-crate.glb").read_bytes() == b"glb"
    url = "/api/studio/projects/assets-dir"
    assert admin.put(url, json={"assets_dir": "art"}).json()["assets_dir"] == "art"
    assert admin.put(url, json={"assets_dir": "../out"}).status_code == 400


def test_the_chat_gallery_takes_only_the_projects_files(admin: TestClient, tmp_path: Path) -> None:
    asset_id = new_asset(admin)
    version = tmp_path / "library" / asset_id / "v0001"
    version.mkdir()
    (version / "turn.mp4").write_bytes(b"film")
    context = ToolContext(admin.app.state.db.engine, 1, "admin", admin.app.state.settings.data_dir)
    run = RunContext(deps=context, model=TestModel(), usage=RunUsage())
    film = agent_ui.File(asset_id=asset_id, version="v0001", path="turn.mp4")
    for block in (
        agent_ui.Block(type="video", **film.model_dump(exclude={"label"})),
        agent_ui.Block(type="gallery", files=[film]),
    ):
        assert agent_ui.show_ui(run, blocks=[block]).startswith("Shown to the person.")
    for files in ([], [film, film.model_copy(update={"path": "../../secret.txt"})]):
        with pytest.raises(ModelRetry):
            agent_ui.show_ui(run, blocks=[agent_ui.Block(type="gallery", files=files)])


def test_notes_are_kept_on_the_asset(admin: TestClient, tmp_path: Path) -> None:
    asset_id = new_asset(admin)
    version = tmp_path / "library" / asset_id / "v0001"
    version.mkdir()
    (version / "version.json").write_text("{}", "utf-8")
    url = f"/api/studio/assets/{asset_id}/notes"
    body = {"version": "v0001", "text": "--taller", "point": [0, 1, 0]}
    note = admin.post(url, json=body)
    assert note.status_code == 201, note.text
    assert admin.post(f"{url}/n1/reply", json={"text": "-1 cm"}).status_code == 200
    assert admin.put(f"{url}/n1", json={"status": "done"}).status_code == 200
    (kept,) = admin.get(url).json()
    assert (kept["text"], kept["state"], kept["replies"][0]["text"]) == (
        "--taller",
        "done",
        "-1 cm",
    )
    assert admin.put(f"{url}/n1", json={"status": "gone"}).status_code == 400


def test_a_token_cannot_approve_a_change_script(admin: TestClient) -> None:
    secret = token(admin, full_control=True)
    body = {"version": "v0001", "stage": "change", "approve": True}
    arguments = {"asset_id": new_asset(admin), "body": body}
    res = rpc(admin, secret, "tools/call", name="decide_gate", arguments=arguments)
    result = res.json()["result"]
    assert result["isError"] and "in the web app" in result["content"][0]["text"]


def test_marketplace_keys_are_a_persons_and_never_come_back(app, admin: TestClient) -> None:
    from prometheus.studio import market_keys

    saved = admin.put("/api/studio/market/polypizza/key", json={"key": "test-key-123"})
    assert saved.status_code == 200, saved.text
    assert "test-key-123" not in saved.text + admin.get("/api/studio/market").text
    assert {r["source"]: r["key"] for r in saved.json()}["polypizza"] == "apollo"
    data_dir = app.state.settings.data_dir
    assert market_keys.env(data_dir) == {"POLYPIZZA_API_KEY": "test-key-123"}
    assert b"test-key-123" not in (data_dir / "studio" / "market-keys").read_bytes()
    assert admin.put("/api/studio/market/polypizza/key", json={"key": "a b"}).status_code == 400
    # A token is an agent's: it is offered no way to set a key, and cannot approve a download.
    secret = token(admin, full_control=True)
    assert not {n for n in names(admin, secret) if "market_key" in n}
    body = {"version": "v0001", "stage": "download", "approve": True}
    arguments = {"asset_id": new_asset(admin), "body": body}
    res = rpc(admin, secret, "tools/call", name="decide_gate", arguments=arguments)
    result = res.json()["result"]
    assert result["isError"] and "in the web app" in result["content"][0]["text"]
    # Nor can it send anything to a remote service: that opt-in is a person's.
    run = {"pipeline": "prop-3d", "params": {}, "allow_remote": True}
    arguments = {"asset_id": arguments["asset_id"], "body": run}
    res = rpc(admin, secret, "tools/call", name="run_asset", arguments=arguments)
    result = res.json()["result"]
    assert result["isError"] and "opts in" in result["content"][0]["text"], result
    values = {"id": arguments["asset_id"], "allow_remote": True}
    body = {"command": ["asset", "run"], "values": values}
    res = rpc(admin, secret, "tools/call", name="start_command", arguments={"body": body})
    result = res.json()["result"]
    assert result["isError"] and "opts in" in result["content"][0]["text"], result
    admin.put("/api/studio/market/polypizza/key", json={"key": ""})
    assert market_keys.env(data_dir) == {}
    # A model search is only of a marketplace, not of the other service with a key.
    res = admin.get("/api/studio/market/huggingface/search", params={"query": "barrel"})
    assert res.status_code == 400, res.text


def test_agents_cannot_submit_blender_scripts(app, admin: TestClient) -> None:
    asset_id = new_asset(admin)
    ctx = SimpleNamespace(
        deps=ToolContext(app.state.db.engine, 1, "admin", app.state.settings.data_dir)
    )
    by_name = {t.name: t.function for t in TOOLS}
    assert not {"create_model", "change_model"} & set(by_name)
    for tool in ("run_pipeline", "propose_run"):
        with pytest.raises(ModelRetry, match="run_build_script"):
            by_name[tool](ctx, asset_id, "create-3d", {"script": "pass"})


def test_skills_are_read_from_their_own_folder_only(app, admin: TestClient) -> None:
    ctx = SimpleNamespace(
        deps=ToolContext(app.state.db.engine, 1, "admin", app.state.settings.data_dir)
    )
    by_name = {t.name: t.function for t in TOOLS}
    skills = {s["name"]: s for s in by_name["list_skills"](ctx)}
    assert {"apollo-assets", "build-game", "design-game", "lead-team"} <= set(skills)
    for name, skill in skills.items():
        for path in skill.get("files", ["SKILL.md"]):
            assert by_name["read_skill"](ctx, name, path)
    for name, path in [
        ("..", "SKILL.md"),
        ("apollo-assets", "../NOTICE"),
        ("apollo-assets", "x.md"),
    ]:
        with pytest.raises(ModelRetry):
            by_name["read_skill"](ctx, name, path)


def test_engine_skills_follow_the_projects_engine(app, tmp_path: Path, monkeypatch) -> None:
    ctx = SimpleNamespace(
        deps=ToolContext(app.state.db.engine, 1, "admin", app.state.settings.data_dir)
    )
    by_name = {t.name: t.function for t in TOOLS}
    project = SimpleNamespace(name="game", repo_root=tmp_path)
    monkeypatch.setattr(skill_tools, "active_project", lambda _: project)
    # The library is what a person adds from the catalog.
    library = tmp_path / "library"
    for name in (
        "godot-physics",
        "godot-tilemap",
        "unity-physics",
        "unreal-packaging",
        "phaser-core",
        "web-game-playtest",
        "audio-design",
        "platformer",
    ):
        (library / name).mkdir(parents=True)
        header = f"---\nname: {name}\ndescription: About {name}\n---\n\nText.\n"
        (library / name / "SKILL.md").write_text(header)
    plan = catalog.inspect(app.state.settings.data_dir, "skills", str(library))
    catalog.install(app.state.settings.data_dir, plan.hash)

    def listed() -> set[str]:
        return {s["name"] for s in by_name["list_skills"](ctx)}

    every = listed()
    engine_skills = {"godot-physics", "unity-physics", "unreal-packaging", "phaser-core"}
    assert engine_skills <= every
    # The library comes by name; what a task needs is searched for.
    by_skill = {s["name"]: s for s in by_name["list_skills"](ctx)}
    assert by_skill["godot-physics"] == {"name": "godot-physics"}
    assert by_skill["apollo-assets"]["description"]
    [best, *others] = by_name["list_skills"](ctx, "godot tilemap autotiling")
    assert best["name"] == "godot-tilemap" and best["description"] and "SKILL.md" in best["files"]
    assert len(others) < skill_tools.MATCHES
    (tmp_path / "project.godot").write_text("")
    godot = listed()
    assert {"godot-physics", "apollo-assets", "audio-design", "platformer"} <= godot
    assert not {"unity-physics", "unreal-packaging", "phaser-core"} & godot
    (tmp_path / "project.godot").unlink()
    (tmp_path / "package.json").write_text("{}")
    web = listed()
    assert {"phaser-core", "web-game-playtest"} <= web
    assert "godot-physics" not in web
    # Left off the list, but a skill that names another can still send the agent to it.
    assert by_name["read_skill"](ctx, "godot-physics")


def test_only_models_of_the_project_can_be_imported(app, admin: TestClient, tmp_path: Path) -> None:
    folder, outside = tmp_path / "project", tmp_path / "outside"
    (folder / "art").mkdir(parents=True)
    (folder / "apollo").mkdir()
    outside.mkdir()
    for path in (folder / "art" / "a.glb", folder / "apollo" / "made.glb", outside / "b.glb"):
        path.write_bytes(b"glTF")
    (folder / "art" / "link.glb").symlink_to(outside / "b.glb")
    project = SimpleNamespace(folder=folder)
    assert [m["path"] for m in assets.project_models(project)] == ["art/a.glb"]
    with pytest.raises(ValueError, match="not a model in this project"):
        assets.import_model(None, project, "../outside/b.glb", "B", "prop")


def test_agents_over_mcp_can_propose_but_not_approve(admin: TestClient) -> None:
    plain, full = token(admin), token(admin, full_control=True)
    listed = rpc(admin, plain, "tools/list").json()["result"]["tools"]
    assert "add_finishes" not in {t["name"] for t in listed}
    hello = {"protocolVersion": "2025-06-18", "capabilities": {}}
    hello["clientInfo"] = {"name": "test", "version": "1"}
    said = rpc(admin, plain, "initialize", **hello).json()["result"]["instructions"]
    assert "list_skills" in said
    listed = rpc(admin, full, "tools/list").json()["result"]["tools"]
    assert len(listed) == len({t["name"] for t in listed})
    # A route and a tool of one name: every agent gets the tool's arguments.
    [make] = [t for t in listed if t["name"] == "create_asset"]
    assert "name" in make["inputSchema"]["properties"]
    assert "add_finishes" in names(admin, full)
    # The token a chat's own agent gets: it may propose, and nothing else that needs approval.
    with temporary_token(user_id(admin, "admin")) as agent:
        offered = names(admin, agent)
        assert {"import_project_model", "add_note", "read_skill"} <= offered
        assert not {"run_pipeline", "publish_asset", "decide_gate"} & offered
        # A refusal says why, so that the agent can correct itself.
        res = rpc(admin, agent, "tools/call", name="read_skill", arguments={"name": "nope"})
        result = res.json()["result"]
        assert result["isError"] and "list_skills" in result["content"][0]["text"]


def test_an_agents_run_names_only_the_projects_files(app, admin: TestClient) -> None:
    by_name = {t.name: t for t in TOOLS}
    context = ToolContext(app.state.db.engine, 1, "admin", app.state.settings.data_dir)
    ctx = SimpleNamespace(deps=context)
    asset = by_name["create_asset"].function(ctx, "Thief")["id"]
    ask = by_name["propose_run"].function
    with pytest.raises(ModelRetry, match="inside the project"):
        ask(ctx, asset, "copy-3d", {"path": "/etc/passwd"})
    with pytest.raises(ModelRetry, match="only be set by the person"):
        ask(ctx, asset, "prop-3d", {"brushes": "[]"})
    assert by_name["log_asset"].function(ctx, asset, "Intent: a crate.") == "Added."
    assert "a crate" in by_name["read_asset_log"].function(ctx, asset)


def test_an_agent_is_told_why_and_reads_no_scripts_back(app, admin: TestClient) -> None:
    by_name = {t.name: t.function for t in TOOLS}
    ctx = SimpleNamespace(
        deps=ToolContext(app.state.db.engine, 1, "admin", app.state.settings.data_dir)
    )
    with pytest.raises(ModelRetry, match="nope"):
        by_name["show_asset"](ctx, "nope")
    shown = library._without_scripts({"params": {"script": "x" * 300}, "stages": [{"script": "a"}]})
    assert "left out" in shown["params"]["script"] and shown["stages"] == [{"script": "a"}]


def test_a_build_script_needs_no_card_and_stays_from_those_who_only_look(monkeypatch) -> None:
    tool = next(t for t in TOOLS if t.name == "run_build_script")
    assert not tool.requires_approval
    assert "run_build_script" not in offered_tools(TOOLS)
    assert "run_build_script" in offered_tools(TOOLS, proposing=True)

    ran: list[str] = []
    monkeypatch.setattr(
        assets.processing, "run_json", lambda project, *args, **k: ran.extend(args) or {}
    )
    assets.build(None, "crate", "lid", "pass", "v0001", look=False)
    assert ran[:2] == ["blender", "crate"]
    assert ran[3:] == ["--name=lid", "--start=v0001", "--no-look"]
    with pytest.raises(ValueError):
        assets.build(None, "crate", "lid", "pass", "../x", look=True)


@pytest.mark.parametrize(
    ("path", "content", "engine"),
    [
        (
            "project.godot",
            'config/features=PackedStringArray("4.4", "Forward Plus")\n',
            {"id": "godot", "version": "4.4"},
        ),
        (
            "Game.uproject",
            '{"EngineAssociation": "5.9"}',
            {"id": "unreal", "version": "5.9"},
        ),
        (
            "ProjectSettings/ProjectVersion.txt",
            "m_EditorVersion: 6000.0.23f1\n",
            {"id": "unity", "version": "6000.0.23f1"},
        ),
        (
            "package.json",
            '{"dependencies": {"three": "^0.168.0"}}',
            {"id": "threejs", "version": "^0.168.0"},
        ),
        ("package.json", '{"dependencies": {"react": "19"}}', None),
    ],
)
def test_a_project_knows_its_engine(
    admin: TestClient, tmp_path: Path, path: str, content: str, engine: dict | None
) -> None:
    folder = tmp_path / "my-game"
    (folder / path).parent.mkdir(parents=True)
    (folder / path).write_text(content, "utf-8")
    open_folder(admin, folder)
    marker = json.loads((folder / "apollo" / "project.json").read_text("utf-8"))
    assert marker.get("engine") == engine
    assert admin.get("/api/studio/overview").json()["engine"] == engine


def test_brief_and_tasks_live_in_the_project(admin: TestClient, tmp_path: Path) -> None:
    assert admin.get("/api/studio/overview").json()["folder"] is None
    assert admin.post("/api/studio/overview/tasks", json={"title": "x"}).status_code == 400
    folder = tmp_path / "my-game"
    folder.mkdir()
    open_folder(admin, folder)
    assert admin.put("/api/studio/overview/brief", json={"text": "A dungeon."}).is_success
    task = admin.post("/api/studio/overview/tasks", json={"title": " Add a door "}).json()
    assert task["title"] == "Add a door"
    url = f"/api/studio/overview/tasks/{task['id']}"
    assert admin.patch(url, json={"status": "done"}).is_success
    shown = admin.get("/api/studio/overview").json()
    assert shown["brief"] == "A dungeon."
    assert [t["status"] for t in shown["tasks"]] == ["done"]
    assert (folder / "apollo" / "brief.md").read_text("utf-8") == "A dungeon."
    assert admin.delete(url).is_success
    assert admin.get("/api/studio/overview").json()["tasks"] == []


def test_a_damaged_task_list_is_left_alone(admin: TestClient, tmp_path: Path) -> None:
    folder = tmp_path / "my-game"
    folder.mkdir()
    open_folder(admin, folder)
    (folder / "apollo" / "tasks.json").write_text("{oops", "utf-8")
    assert admin.post("/api/studio/overview/tasks", json={"title": "x"}).status_code == 400
    assert (folder / "apollo" / "tasks.json").read_text("utf-8") == "{oops"


def test_the_agent_is_told_when_to_show_an_interface() -> None:
    assert chat.guides(TOOLS) == [agent_ui.GUIDE]


def test_a_block_with_nothing_to_draw_is_sent_back(tmp_path: Path) -> None:
    ctx = SimpleNamespace(deps=SimpleNamespace(data_dir=tmp_path))
    wrong = agent_ui.Block(type="stats", fields=[agent_ui.Input(name="a", label="A")])
    with pytest.raises(ModelRetry, match="needs `items`"):
        agent_ui.show_ui(ctx, blocks=[wrong])


@pytest.mark.parametrize(
    ("given", "said"),
    [
        ({"type": "bars", "items": [{"label": "a", "value": "1.0 m"}]}, "numbers without units"),
        ({"type": "line", "columns": ["x", "y"], "rows": [["a", 1, 2]]}, "a number per series"),
        ({"type": "form", "fields": [{"name": "s", "label": "S", "kind": "multi"}]}, "options"),
    ],
)
def test_a_chart_or_field_that_would_draw_wrong_is_sent_back(
    tmp_path: Path, given: dict, said: str
) -> None:
    ctx = SimpleNamespace(deps=SimpleNamespace(data_dir=tmp_path))
    with pytest.raises(ModelRetry, match=said):
        agent_ui.show_ui(ctx, blocks=[agent_ui.Block(**given)])


def test_a_page_of_the_agents_own_needs_its_code_and_a_sensible_height(tmp_path: Path) -> None:
    ctx = SimpleNamespace(deps=SimpleNamespace(data_dir=tmp_path))
    with pytest.raises(ModelRetry, match="needs `text`"):
        agent_ui.show_ui(ctx, blocks=[agent_ui.Block(type="custom")])
    with pytest.raises(ValueError, match="height"):
        agent_ui.Block(type="custom", text="<p>hi</p>", height=5000)


def _calls(*args: dict) -> list:
    """A history with these show_ui calls, each shown."""
    history: list = []
    for number, given in enumerate(args):
        call = f"call-{number}"
        history.append(ModelResponse(parts=[ToolCallPart("show_ui", given, call)]))
        history.append(ModelRequest(parts=[ToolReturnPart("show_ui", "Shown", call)]))
    return history


def test_a_change_names_only_what_differs(tmp_path: Path) -> None:
    text = {"type": "text", "text": "a"}
    history = _calls(
        {"blocks": [{**text, "title": "One"}, {**text, "id": "notes"}]},
        # A question alone is not what gets changed.
        {"blocks": [{"type": "form", "fields": [{"name": "n", "label": "N"}]}]},
        {"change": True, "blocks": [{**text, "text": "b", "id": "notes"}, {**text}]},
    )
    assert [(b["id"], b["text"]) for b in agent_ui.current(history)] == [
        ("b1", "a"),
        ("notes", "b"),
        ("b2", "a"),
    ]
    # A call that was sent back never reached the person.
    refused = ToolReturnPart("show_ui", "needs `items`", "no", outcome="retried")
    history += [
        ModelResponse(parts=[ToolCallPart("show_ui", {"blocks": [text]}, "no")]),
        ModelRequest(parts=[refused]),
    ]
    assert len(agent_ui.current(history)) == 3
    ctx = SimpleNamespace(deps=SimpleNamespace(data_dir=tmp_path), messages=history)
    said = agent_ui.show_ui(ctx, change=True, remove=["b1", "b2"])
    assert said.startswith("Shown to the person. Blocks, by id: notes (text).")
    with pytest.raises(ModelRetry, match="give its id"):
        agent_ui.show_ui(ctx, change=True, blocks=[agent_ui.Block(**text)])
    with pytest.raises(ModelRetry, match="No block"):
        agent_ui.show_ui(ctx, change=True, remove=["gone"])
    with pytest.raises(ModelRetry, match="its own id"):
        agent_ui.show_ui(ctx, blocks=[agent_ui.Block(id="x", **text)] * 2)
    # An agent that brings no history is taken at its word.
    ctx.messages = []
    assert agent_ui.show_ui(ctx, change=True, remove=["b1"]) == "Shown to the person."


def test_blocks_sent_as_text_are_read(tmp_path: Path) -> None:
    block = {"type": "text", "text": "a"}
    said = json.dumps([block]) + "}"  # as one model sent it
    validator = Tool(agent_ui.show_ui).function_schema.validator
    assert validator.validate_python({"blocks": said})["blocks"][0].text == "a"
    with pytest.raises(ValueError, match="breaks at character"):
        validator.validate_python({"blocks": said + " and more"})
    with pytest.raises(ValueError, match="breaks at character"):
        validator.validate_python({"blocks": '[{"rows": [["a"]}]'})
    assert agent_ui.current(_calls({"blocks": said})) == [{**block, "id": "b1"}]
    context = SimpleNamespace(data_dir=tmp_path)
    assert agent_ui.ready(context, {"blocks": said}, complete=True) == {"blocks": [block]}


def test_an_installed_agent_program_is_found_after_the_persons_own(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("APOLLO_CLAUDE_ACP_DIR", str(tmp_path / "acp"))
    monkeypatch.setenv("PATH", "/usr/bin")
    studio._find_installed_agents()
    studio._find_installed_agents()
    found = str(tmp_path / "acp" / "node_modules" / ".bin")
    assert os.environ["PATH"].split(os.pathsep) == ["/usr/bin", found]


def test_a_node_pack_is_approved_by_a_person_for_the_files_they_saw(
    admin: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pack = tmp_path / "nodes" / "words"
    pack.mkdir(parents=True)
    (pack / "nodes.py").write_text(
        'import apollo\nclass A(apollo.Node):\n    RETURN_TYPES = ("IMAGE",)\n', "utf-8"
    )
    monkeypatch.setenv("APOLLO_NODES", str(tmp_path / "nodes"))
    monkeypatch.setenv("APOLLO_NODE_APPROVALS", str(tmp_path / "approvals.json"))
    [listed] = admin.get("/api/studio/node-packs").json()["packs"]
    assert listed["name"] == "words" and not listed["approved"]
    url = "/api/studio/node-packs/words/approve"
    assert admin.post(url, json={"hash": "0" * 64}).status_code >= 400
    assert admin.post(url, json={"hash": listed["hash"]}).json()["approved"]
    assert "custom.words.A" in admin.get("/api/studio/workflow-types").json()["types"]
    # The command runner is also an agent's tool.
    body = {"command": ["nodes", "approve"], "values": {"name": "words", "hash": listed["hash"]}}
    assert admin.post("/api/studio/commands", json=body).status_code >= 400
    assert not admin.post("/api/studio/node-packs/words/revoke").json()["approved"]


def test_a_comfyui_workflow_is_approved_by_a_person_for_the_file_they_saw(
    admin: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "comfy").mkdir()
    (tmp_path / "comfy" / "castle.json").write_text(
        '{"9": {"class_type": "SaveImage", "inputs": {}}}', "utf-8"
    )
    monkeypatch.setenv("APOLLO_COMFY", str(tmp_path / "comfy"))
    monkeypatch.setenv("APOLLO_NODE_APPROVALS", str(tmp_path / "approvals.json"))
    [listed] = admin.get("/api/studio/comfy-workflows").json()["workflows"]
    assert listed["name"] == "castle" and not listed["approved"]
    url = "/api/studio/comfy-workflows/castle/approve"
    assert admin.post(url, json={"hash": "0" * 64}).status_code >= 400
    assert admin.post(url, json={"hash": listed["hash"]}).json()["approved"]
    types = admin.get("/api/studio/workflow-types").json()["types"]
    assert types["comfy.run"]["params"]["workflow"]["choices"] == ["castle"]
    # The command runner is also an agent's tool.
    body = {"command": ["comfy", "approve"], "values": {"name": "castle", "hash": listed["hash"]}}
    assert admin.post("/api/studio/commands", json=body).status_code >= 400
    assert not admin.post("/api/studio/comfy-workflows/castle/revoke").json()["approved"]


def test_a_skill_passed_over_for_a_job_is_not_listed(app, admin: TestClient) -> None:
    data_dir = app.state.settings.data_dir
    ctx = SimpleNamespace(deps=ToolContext(app.state.db.engine, 1, "admin", data_dir))
    by_name = {t.name: t.function for t in TOOLS}
    for name in ("paint", "bake"):
        folder = data_dir / "assistant" / "skills" / name
        folder.mkdir(parents=True)
        (folder / "SKILL.md").write_text(f"About {name}")
        skill_jobs.tag(data_dir, name, ["texturing"])
    skill_jobs.tag(data_dir, "apollo-assets", ["texturing"])
    skill_jobs.prefer(data_dir, "texturing", "paint")
    listed = {s["name"]: s for s in by_name["list_skills"](ctx)}
    assert "paint" in listed and not {"bake", "apollo-assets"} & set(listed)
    assert by_name["read_skill"](ctx, "bake") == "About bake"
    # One that does something else too stays, and says which to use.
    skill_jobs.tag(data_dir, "bake", ["texturing", "lighting"])
    listed = {s["name"]: s for s in by_name["list_skills"](ctx)}
    assert listed["bake"]["use_instead"] == {"texturing": "paint"}
    # The project being worked on may choose another.
    [project] = admin.get("/api/ai/skill-jobs").json()["scopes"]
    skill_jobs.prefer(data_dir, "texturing", "bake", project)
    listed = {s["name"]: s for s in by_name["list_skills"](ctx)}
    assert "bake" in listed and "paint" not in listed
