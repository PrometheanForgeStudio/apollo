"""A new game, and the builds an agent makes of it."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Request, status
from pydantic import BaseModel, Field

from muse_server import task_list
from prometheus import audit
from prometheus.auth.deps import AdminUser, DbSession
from prometheus.db.models import AiConversation
from prometheus.studio import builds, overview, play
from prometheus.studio.api.common import Active, Projects, StudioRoute, data_dir_of
from prometheus.studio.api.projects import project_out
from prometheus.studio.new_game import new_project

router = APIRouter(route_class=StudioRoute)


class NewGame(BaseModel):
    parent: str = Field(min_length=1, max_length=4000)
    name: str = Field(min_length=1, max_length=80)
    engine: Literal["godot", "threejs", "unreal"] = "godot"


@router.post("/projects/new-game")
def new_game(body: NewGame, project: Active, store: Projects, me: AdminUser, db: DbSession) -> dict:
    """A minimal game in a new folder, opened as a project."""
    version = overview.unreal_version(project) if body.engine == "unreal" else ""
    folder = new_project(Path(body.parent).expanduser(), body.name, body.engine, version)
    project = store.open(str(folder))
    overview.engine(project)
    audit.record(db, me.user.username, "studio.project.new", project.name)
    return project_out(project)


class BuildChat(BaseModel):
    conversation_id: str = Field(min_length=1, max_length=32)


class MergeIn(BaseModel):
    version: str = Field(min_length=64, max_length=64)


@router.post("/overview/tasks/{task_id}/build")
def start_build(
    task_id: str, request: Request, project: Active, me: AdminUser, db: DbSession
) -> dict:
    """The task's branch and the user's chat on it, if there is one."""
    data = data_dir_of(request)
    build = builds.start(data, project, task_id)
    audit.record(db, me.user.username, "studio.build.start", build["branch"])
    chat = build["conversations"].get(str(me.user.id))
    row = db.get(AiConversation, chat) if chat else None
    task = next((t for t in task_list.tasks(project) if t.get("id") == task_id), {})
    return {
        "id": build["id"],
        "branch": build["branch"],
        "checks": play.criteria_states(task.get("criteria", []), None),
        "conversation_id": row.id if row and row.user_id == me.user.id else None,
    }


@router.get("/builds/{build_id}")
def get_build(build_id: str, request: Request, project: Active, me: AdminUser) -> dict:
    data = data_dir_of(request)
    chat = builds.get(data, project, build_id)["conversations"].get(str(me.user.id))
    shown = builds.changes(data, project, build_id)
    tests = play.branch_tests(data, project, build_id)
    if tests and shown["status"] == "open":
        copy = Path(builds.get(data, project, build_id)["worktree"])
        tests = play.compared({"tests": tests}, copy)["tests"]
    else:
        tests = None
    checks = play.criteria_states(shown["criteria"], tests)
    return {**shown, "tests": tests, "checks": checks, "conversation_id": chat}


@router.put("/builds/{build_id}/conversation", status_code=status.HTTP_204_NO_CONTENT)
def set_build_chat(
    build_id: str,
    body: BuildChat,
    request: Request,
    project: Active,
    me: AdminUser,
    db: DbSession,
) -> None:
    row = db.get(AiConversation, body.conversation_id)
    if not row or row.user_id != me.user.id:
        raise ValueError("no such conversation")
    builds.link(data_dir_of(request), project, build_id, me.user.id, row.id)


@router.post("/builds/{build_id}/merge", status_code=status.HTTP_204_NO_CONTENT)
def merge_build(
    build_id: str,
    body: MergeIn,
    request: Request,
    project: Active,
    me: AdminUser,
    db: DbSession,
) -> None:
    builds.merge(data_dir_of(request), project, build_id, body.version)
    audit.record(db, me.user.username, "studio.build.merge", build_id)


@router.post("/builds/{build_id}/retry", status_code=status.HTTP_204_NO_CONTENT)
def retry_build(
    build_id: str, request: Request, project: Active, me: AdminUser, db: DbSession
) -> None:
    """Let agents work on a branch that was blocked for failing its tests."""
    builds.retry(data_dir_of(request), project, build_id)
    audit.record(db, me.user.username, "studio.build.retry", build_id)


@router.delete("/builds/{build_id}", status_code=status.HTTP_204_NO_CONTENT)
def discard_build(
    build_id: str, request: Request, project: Active, me: AdminUser, db: DbSession
) -> None:
    builds.discard(data_dir_of(request), project, build_id)
    audit.record(db, me.user.username, "studio.build.discard", build_id)
