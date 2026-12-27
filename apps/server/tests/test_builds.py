"""A task's branch: made, reviewed, merged or discarded, against real Git."""

import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from prometheus import workspace
from prometheus.studio import builds


@pytest.fixture(autouse=True)
def identity(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Commits need a name. The person's own settings are kept out of the test."""
    config = tmp_path / "gitconfig"
    config.write_text("[user]\n\tname = Test\n\temail = test@example.invalid\n", "utf-8")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    (tmp_path / ".gitconfig").write_text(config.read_text("utf-8"), "utf-8")


def git(folder: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=folder, capture_output=True, text=True, check=True)
    return done.stdout.strip()


@pytest.fixture
def game(admin: TestClient, tmp_path: Path) -> Path:
    res = admin.post(
        "/api/studio/projects/new-godot", json={"parent": str(tmp_path), "name": "Dungeon"}
    )
    assert res.status_code == 200, res.text
    return tmp_path / "Dungeon"


def task_build(admin: TestClient, title: str = "Add a door") -> tuple[str, str]:
    task = admin.post("/api/studio/overview/tasks", json={"title": title}).json()
    made = admin.post(f"/api/studio/overview/tasks/{task['id']}/build")
    assert made.status_code == 200, made.text
    return task["id"], made.json()["id"]


def copy_of(app, build_id: str) -> Path:
    return app.state.settings.data_dir.resolve() / "studio" / "worktrees" / build_id


def read(admin: TestClient, build_id: str) -> dict:
    return admin.get(f"/api/studio/builds/{build_id}").json()


def tasks(admin: TestClient) -> list[dict]:
    return admin.get("/api/studio/overview").json()["tasks"]


def merge(admin: TestClient, build_id: str, version: str):
    return admin.post(f"/api/studio/builds/{build_id}/merge", json={"version": version})


def test_a_new_game_is_a_godot_repository(admin: TestClient, game: Path) -> None:
    assert git(game, "log", "--format=%s") == "chore: new Godot game"
    assert admin.get("/api/studio/overview").json()["engine"]["id"] == "godot"
    again = admin.post(
        "/api/studio/projects/new-godot", json={"parent": str(game.parent), "name": game.name}
    )
    assert again.status_code == 400


def test_a_task_is_built_on_a_branch_and_merged(app, admin: TestClient, game: Path) -> None:
    task, build = task_build(admin)
    copy = copy_of(app, build)
    assert git(copy, "branch", "--show-current").startswith("apollo/")
    assert tasks(admin)[0]["status"] == "doing" and tasks(admin)[0]["build"] == build
    (copy / "door.gd").write_text("extends Node\n", "utf-8")
    (copy / "apollo").mkdir()
    (copy / "apollo" / "brief.md").write_text("not yours", "utf-8")
    shown = read(admin, build)
    assert shown["files"] == [{"status": "A", "path": "door.gd"}]
    assert "+extends Node" in shown["diff"]
    assert not (game / "door.gd").exists()

    assert merge(admin, build, shown["version"]).is_success
    assert (game / "door.gd").read_text("utf-8") == "extends Node\n"
    assert git(game, "log", "-1", "--format=%s") == "Add a door"
    assert git(game, "branch", "--list", "apollo/*") == ""
    assert not copy.exists()
    assert tasks(admin)[0]["status"] == "done" and tasks(admin)[0]["id"] == task
    assert read(admin, build)["status"] == "merged"


def test_only_what_was_read_is_merged(app, admin: TestClient, game: Path) -> None:
    _, build = task_build(admin)
    (copy_of(app, build) / "a.gd").write_text("one\n", "utf-8")
    version = read(admin, build)["version"]
    (copy_of(app, build) / "a.gd").write_text("two\n", "utf-8")
    refused = merge(admin, build, version)
    assert refused.status_code == 400 and "read it again" in refused.json()["detail"]
    assert not (game / "a.gd").exists()


def test_the_persons_own_changes_are_never_touched(app, admin: TestClient, game: Path) -> None:
    _, build = task_build(admin)
    (copy_of(app, build) / "main.tscn").write_text("agent\n", "utf-8")
    version = read(admin, build)["version"]
    (game / "main.tscn").write_text("mine, not committed\n", "utf-8")
    assert merge(admin, build, version).status_code == 400
    assert (game / "main.tscn").read_text("utf-8") == "mine, not committed\n"

    # Committed, it conflicts: refused, and the game is left as it was.
    git(game, "commit", "-am", "mine")
    version = read(admin, build)["version"]
    refused = merge(admin, build, version)
    assert refused.status_code == 400, refused.text
    assert (game / "main.tscn").read_text("utf-8") == "mine, not committed\n"
    assert git(game, "status", "--porcelain", "--untracked-files=no") == ""
    assert read(admin, build)["status"] == "open"


def test_a_hook_the_agent_wrote_does_not_run(app, admin: TestClient, game: Path) -> None:
    git(game, "config", "core.hooksPath", "hooks")
    _, build = task_build(admin)
    hooks = copy_of(app, build) / "hooks"
    hooks.mkdir()
    marker = game.parent / "ran"
    (hooks / "pre-commit").write_text(f"#!/bin/sh\ntouch '{marker}'\n", "utf-8")
    (hooks / "pre-commit").chmod(0o755)
    assert merge(admin, build, read(admin, build)["version"]).is_success
    assert not marker.exists()


def test_a_tasks_chat_works_in_its_copy_and_never_falls_back(
    app, admin: TestClient, game: Path
) -> None:
    data = app.state.settings.data_dir
    _, build = task_build(admin)
    chat = admin.post("/api/ai/conversations", json={"title": "door"}).json()["id"]
    url = f"/api/studio/builds/{build}/conversation"
    assert admin.put(url, json={"conversation_id": chat}).is_success
    assert builds.chat_root(data, chat) == copy_of(app, build)
    assert workspace.agent_root(data, chat) == copy_of(app, build)
    assert workspace.agent_root(data, "another") == game.resolve()
    assert admin.delete(f"/api/studio/builds/{build}").is_success
    assert tasks(admin)[0]["status"] == "todo"
    assert workspace.agent_root(data, chat) == copy_of(app, build)
    assert not copy_of(app, build).exists()


def test_no_repository_no_branch(admin: TestClient, tmp_path: Path) -> None:
    folder = tmp_path / "plain"
    folder.mkdir()
    assert admin.post("/api/studio/projects/open", json={"path": str(folder)}).is_success
    task = admin.post("/api/studio/overview/tasks", json={"title": "x"}).json()
    refused = admin.post(f"/api/studio/overview/tasks/{task['id']}/build")
    assert refused.status_code == 400 and "Git repository" in refused.json()["detail"]
