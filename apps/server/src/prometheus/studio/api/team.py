"""The team's tasks and board, the brief, the design pages and the autopilot."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Request, status
from pydantic import BaseModel, Field

from muse_server import activity, autopilot, task_list, team
from muse_server.projects import Project
from prometheus import audit
from prometheus.auth.deps import AdminUser, DbSession
from prometheus.studio import builds, design, overview, play
from prometheus.studio.api.common import Active, StudioRoute, data_dir_of

router = APIRouter(route_class=StudioRoute)


class Brief(BaseModel):
    text: str = Field(max_length=20_000)


class NewTask(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    detail: str = Field(default="", max_length=4000)
    criteria: list[str] = Field(default=[], max_length=task_list.MAX_CRITERIA)
    role: str = Field(default="", max_length=40)
    depends_on: list[str] = Field(default=[], max_length=50)
    priority: Literal["", "low", "medium", "high"] = ""


class Subtask(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    done: bool = False


class TaskChange(BaseModel):
    """What is left out stays as it was."""

    status: Literal["todo", "doing", "done"] | None = None
    criteria: list[str] | None = Field(default=None, max_length=task_list.MAX_CRITERIA)
    role: str | None = Field(default=None, max_length=40)
    depends_on: list[str] | None = Field(default=None, max_length=50)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    detail: str | None = Field(default=None, max_length=4000)
    priority: Literal["", "low", "medium", "high"] | None = None
    assignee: str | None = Field(default=None, max_length=80)
    subtasks: list[Subtask] | None = Field(default=None, max_length=task_list.MAX_SUBTASKS)
    assets: list[str] | None = Field(default=None, max_length=task_list.MAX_LINKS)


@router.get("/team")
def get_team(project: Active) -> list[dict]:
    """The specialists there are, the game's own included."""
    return [
        {
            "name": r.name,
            "title": r.title,
            "description": r.description,
            "lead": r.lead,
            "own": r.own,
        }
        for r in team.roles(project).values()
    ]


def _tasks(data_dir: Path, project: Project) -> list[dict]:
    """The tasks, each with its branch and what holds it back."""
    branches = builds.open_builds(data_dir, project)
    stuck = builds.blocked(data_dir, project)
    items = task_list.tasks(project)
    auto = autopilot.status(data_dir, project.name)["tasks"]
    return [
        {
            **t,
            "auto": auto.get(t.get("id")),
            "build": branches.get(t.get("id")),
            "waits_for": task_list.waiting_for(t, items),
            "blocked": branches.get(t.get("id")) in stuck,
        }
        for t in items
    ]


@router.get("/overview")
def get_overview(request: Request, project: Active) -> dict:
    """The open folder's engine, brief and tasks. `folder` is null when none is open."""
    if not project.folder or not project.folder.is_dir():
        return {"folder": None, "engine": None, "brief": "", "tasks": [], "last": {}}
    auto = autopilot.status(data_dir_of(request), project.name)
    return {
        "autopilot": {"on": auto["on"], "problem": auto["problem"]},
        "folder": str(project.folder),
        "engine": overview.engine(project),
        "brief": overview.brief(project),
        "last": play.compared(play.last_results(data_dir_of(request), project), project.folder),
        "tasks": _tasks(data_dir_of(request), project),
    }


@router.get("/board")
def get_board(request: Request, project: Active, db: DbSession) -> dict:
    """The tasks with what their agents are doing. Cheap enough to ask for every few seconds:
    unlike the overview, it starts no program."""
    if not project.folder or not project.folder.is_dir():
        return {"folder": None, "brief": "", "tasks": []}
    agents = activity.of_tasks(request.app.state, db, data_dir_of(request), project)
    auto = autopilot.status(data_dir_of(request), project.name)
    return {
        "autopilot": {"on": auto["on"], "problem": auto["problem"]},
        "folder": str(project.folder),
        "brief": overview.brief(project),
        "tasks": [
            {**t, "agent": agents.get(t.get("id"))} for t in _tasks(data_dir_of(request), project)
        ],
    }


@router.put("/overview/brief", status_code=status.HTTP_204_NO_CONTENT)
def put_brief(body: Brief, project: Active, me: AdminUser, db: DbSession) -> None:
    overview.set_brief(project, body.text)
    audit.record(db, me.user.username, "studio.project.brief", project.name)


class DesignPage(BaseModel):
    text: str = Field(max_length=design.MAX_CHARS)


@router.get("/design")
def get_design(project: Active) -> dict:
    """The design document's pages, and the ones most games need with what goes in each."""
    if not project.folder or not project.folder.is_dir():
        return {"folder": None, "pages": [], "suggested": []}
    return {
        "folder": str(project.folder),
        "pages": design.pages(project),
        "suggested": [
            {"name": n, "title": design.title(n), "about": about}
            for n, about in design.SUGGESTED.items()
        ],
    }


@router.get("/design/{name}")
def get_design_page(name: str, project: Active) -> dict:
    return {"name": name, "text": design.read(project, name)}


@router.put("/design/{name}", status_code=status.HTTP_204_NO_CONTENT)
def put_design_page(
    name: str, body: DesignPage, project: Active, me: AdminUser, db: DbSession
) -> None:
    """An empty text removes the page."""
    design.write(project, name, body.text)
    audit.record(db, me.user.username, "studio.design.write", name)


class Autopilot(BaseModel):
    on: bool


# `async`: it shares the lock of the loop that starts the tasks.
@router.put("/autopilot", status_code=status.HTTP_204_NO_CONTENT)
async def set_autopilot(
    body: Autopilot, request: Request, project: Active, me: AdminUser, db: DbSession
) -> None:
    """Let ready tasks of the open game start by themselves, each reviewed before the person."""
    await autopilot.switch(request.app, project.name, body.on, me.user.id, request.scope["server"])
    audit.record(db, me.user.username, "studio.autopilot", "on" if body.on else "off")


@router.post("/overview/tasks", status_code=status.HTTP_201_CREATED)
def add_task(body: NewTask, project: Active) -> dict:
    return task_list.add_task(
        project,
        body.title,
        detail=body.detail,
        criteria=body.criteria,
        role=body.role,
        depends_on=body.depends_on,
        priority=body.priority,
    )


@router.patch("/overview/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def update_task(task_id: str, body: TaskChange, project: Active) -> None:
    if changes := body.model_dump(exclude_none=True, exclude={"status"}):
        task_list.edit_task(project, task_id, **changes)
    if body.status:
        task_list.set_status(project, task_id, body.status)


@router.delete("/overview/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: str, project: Active) -> None:
    task_list.remove_task(project, task_id)
