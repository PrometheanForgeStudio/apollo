"""/api/studio: everything Apollo adds. Admins only, because it runs programs on this machine."""

import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, Field

from prometheus import audit
from prometheus.auth.deps import AdminUser, DbSession, require_admin
from prometheus.db.models import AiConversation
from prometheus.studio import (
    activity,
    assets,
    autopilot,
    builds,
    commands,
    connected,
    conversations,
    design,
    files,
    market_keys,
    overview,
    page_api,
    phone,
    play,
    preview,
    team,
    workflows,
)
from prometheus.studio import projects as project_store
from prometheus.studio.pipeline import PipelineError, run_json
from prometheus.studio.projects import Project, ProjectStore
from prometheus.studio.runs import ACTIVE, RunStore

log = logging.getLogger(__name__)


class StudioRoute(APIRoute):
    """Turns what the studio refuses into a 400 with its reason."""

    def get_route_handler(self) -> Callable[[Request], Awaitable[Response]]:
        handler = super().get_route_handler()

        async def handle(request: Request) -> Response:
            try:
                return await handler(request)
            except (PipelineError, ValueError) as exc:  # ProjectError, CommandError too
                log.warning("%s %s refused: %s", request.method, request.url.path, exc)
                raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc

        return handle


router = APIRouter(
    prefix="/studio", tags=["studio"], dependencies=[require_admin], route_class=StudioRoute
)

UPLOAD_TYPES = {".png", ".jpg", ".jpeg", ".webp", ".wav", ".ogg", *assets.MODEL_FILES}
UPLOAD_TYPES |= {".bin", ".mtl"}  # what a glTF or OBJ names beside it
UPLOAD_LIMIT = 512 * 1024 * 1024
FILE_HEADERS = {
    "Cache-Control": "no-cache",
    # Files in the game folder are data: an SVG or HTML one must not run in the app's origin.
    "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox",
}
Category = Literal[
    "prop", "environment", "character", "sprite", "texture", "ui", "audio", "music", "vfx", "other"
]
Engine = Literal["godot", "unreal", "unity", "generic"]


def _data(request: Request) -> Path:
    return request.app.state.settings.data_dir


def _projects(request: Request) -> ProjectStore:
    return ProjectStore(_data(request))


def _runs(request: Request) -> RunStore:
    return RunStore(_data(request))


def _active(
    request: Request,
    project: Annotated[
        str | None,
        Query(description="The project's name. Without it, the one opened last."),
    ] = None,
) -> Project:
    store = _projects(request)
    return store.get(project) if project else store.active()


Active = Annotated[Project, Depends(_active)]
Projects = Annotated[ProjectStore, Depends(_projects)]
Runs = Annotated[RunStore, Depends(_runs)]


def _file(path: Path | None) -> FileResponse:
    if path is None or not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    types = {".glb": "model/gltf-binary", ".md": "text/plain", ".log": "text/plain"}
    return FileResponse(path, headers=FILE_HEADERS, media_type=types.get(path.suffix.lower()))


# ------------------------------------------------------------------------------------ projects


def _project_out(project: Project) -> dict:
    return {
        "name": project.name,
        "title": project.title,
        "folder": str(project.folder) if project.folder else None,
        "repo_root": str(project.repo_root) if project.repo_root else None,
        "exists": bool(project.repo_root is None or project.repo_root.is_dir()),
        "library": str(project.library),
        "assets_dir": project_store.assets_dir(project),
    }


class FolderPath(BaseModel):
    path: str = Field(min_length=1, max_length=4000)


@router.get("/projects")
def get_projects(store: Projects) -> dict:
    active, projects = store.all()
    return {"active": active, "projects": [_project_out(p) for p in projects]}


@router.get("/folders")
def browse_folders(path: Annotated[str | None, Query(max_length=4000)] = None) -> dict:
    """Folders on the server, to choose a project from. No files are listed."""
    return project_store.browse(path)


@router.post("/projects/open")
def open_project(body: FolderPath, store: Projects, me: AdminUser, db: DbSession) -> dict:
    """Open a folder as a project. The first time, `<folder>/apollo/` is created."""
    project = store.open(body.path)
    overview.engine(project)  # recorded in project.json from the start
    audit.record(db, me.user.username, "studio.project.open", project.name)
    return _project_out(project)


class AssetsDir(BaseModel):
    assets_dir: str = Field(min_length=1, max_length=400)


@router.put("/projects/assets-dir")
def set_assets_dir(
    body: AssetsDir, project: Active, store: Projects, me: AdminUser, db: DbSession
) -> dict:
    """Where the project's finished assets go, relative to its folder."""
    project_store.set_assets_dir(project, body.assets_dir)
    audit.record(db, me.user.username, "studio.project.assets-dir", body.assets_dir)
    return _project_out(store.get(project.name))


@router.post("/projects/import")
def import_library(body: FolderPath, project: Active, me: AdminUser, db: DbSession) -> dict:
    """Copy the assets of another library folder into the project."""
    result = project_store.import_assets(project, body.path)
    audit.record(db, me.user.username, "studio.project.import", project.name)
    return result


@router.post("/projects/{name}/activate", status_code=status.HTTP_204_NO_CONTENT)
def activate_project(name: str, store: Projects) -> None:
    store.activate(name)


@router.delete("/projects/{name}", status_code=status.HTTP_204_NO_CONTENT)
def remove_project(name: str, store: Projects, me: AdminUser, db: DbSession) -> None:
    store.remove(name)
    audit.record(db, me.user.username, "studio.project.remove", name)


# ------------------------------------------------------------------------------------ overview


class Brief(BaseModel):
    text: str = Field(max_length=20_000)


class NewTask(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    detail: str = Field(default="", max_length=4000)
    criteria: list[str] = Field(default=[], max_length=overview.MAX_CRITERIA)
    role: str = Field(default="", max_length=40)
    depends_on: list[str] = Field(default=[], max_length=50)
    priority: Literal["", "low", "medium", "high"] = ""


class Subtask(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    done: bool = False


class TaskChange(BaseModel):
    """What is left out stays as it was."""

    status: Literal["todo", "doing", "done"] | None = None
    criteria: list[str] | None = Field(default=None, max_length=overview.MAX_CRITERIA)
    role: str | None = Field(default=None, max_length=40)
    depends_on: list[str] | None = Field(default=None, max_length=50)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    detail: str | None = Field(default=None, max_length=4000)
    priority: Literal["", "low", "medium", "high"] | None = None
    assignee: str | None = Field(default=None, max_length=80)
    subtasks: list[Subtask] | None = Field(default=None, max_length=overview.MAX_SUBTASKS)
    assets: list[str] | None = Field(default=None, max_length=overview.MAX_LINKS)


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
    items = overview.tasks(project)
    auto = autopilot.status(data_dir, project.name)["tasks"]
    return [
        {
            **t,
            "auto": auto.get(t.get("id")),
            "build": branches.get(t.get("id")),
            "waits_for": overview.waiting_for(t, items),
            "blocked": branches.get(t.get("id")) in stuck,
        }
        for t in items
    ]


@router.get("/overview")
def get_overview(request: Request, project: Active) -> dict:
    """The open folder's engine, brief and tasks. `folder` is null when none is open."""
    if not project.folder or not project.folder.is_dir():
        return {"folder": None, "engine": None, "brief": "", "tasks": [], "last": {}}
    auto = autopilot.status(_data(request), project.name)
    return {
        "autopilot": {"on": auto["on"], "problem": auto["problem"]},
        "folder": str(project.folder),
        "engine": overview.engine(project),
        "brief": overview.brief(project),
        "last": play.compared(play.last_results(_data(request), project), project.folder),
        "tasks": _tasks(_data(request), project),
    }


@router.get("/board")
def get_board(request: Request, project: Active, db: DbSession) -> dict:
    """The tasks with what their agents are doing. Cheap enough to ask for every few seconds:
    unlike the overview, it starts no program."""
    if not project.folder or not project.folder.is_dir():
        return {"folder": None, "brief": "", "tasks": []}
    agents = activity.of_tasks(request.app.state, db, _data(request), project)
    auto = autopilot.status(_data(request), project.name)
    return {
        "autopilot": {"on": auto["on"], "problem": auto["problem"]},
        "folder": str(project.folder),
        "brief": overview.brief(project),
        "tasks": [
            {**t, "agent": agents.get(t.get("id"))} for t in _tasks(_data(request), project)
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
    return overview.add_task(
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
        overview.edit_task(project, task_id, **changes)
    if body.status:
        overview.set_status(project, task_id, body.status)


@router.delete("/overview/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: str, project: Active) -> None:
    overview.remove_task(project, task_id)


class NewGame(BaseModel):
    parent: str = Field(min_length=1, max_length=4000)
    name: str = Field(min_length=1, max_length=80)
    engine: Literal["godot", "threejs", "unreal"] = "godot"


@router.post("/projects/new-game")
def new_game(body: NewGame, project: Active, store: Projects, me: AdminUser, db: DbSession) -> dict:
    """A minimal game in a new folder, opened as a project."""
    version = overview.unreal_version(project) if body.engine == "unreal" else ""
    folder = builds.new_project(Path(body.parent).expanduser(), body.name, body.engine, version)
    project = store.open(str(folder))
    overview.engine(project)
    audit.record(db, me.user.username, "studio.project.new", project.name)
    return _project_out(project)


# -------------------------------------------------------------------------------------- builds


class BuildChat(BaseModel):
    conversation_id: str = Field(min_length=1, max_length=32)


class MergeIn(BaseModel):
    version: str = Field(min_length=64, max_length=64)


@router.post("/overview/tasks/{task_id}/build")
def start_build(
    task_id: str, request: Request, project: Active, me: AdminUser, db: DbSession
) -> dict:
    """The task's branch and the user's chat on it, if there is one."""
    data = _data(request)
    build = builds.start(data, project, task_id)
    audit.record(db, me.user.username, "studio.build.start", build["branch"])
    chat = build["conversations"].get(str(me.user.id))
    row = db.get(AiConversation, chat) if chat else None
    task = next((t for t in overview.tasks(project) if t.get("id") == task_id), {})
    return {
        "id": build["id"],
        "branch": build["branch"],
        "checks": play.criteria_states(task.get("criteria", []), None),
        "conversation_id": row.id if row and row.user_id == me.user.id else None,
    }


@router.get("/builds/{build_id}")
def get_build(build_id: str, request: Request, project: Active, me: AdminUser) -> dict:
    data = _data(request)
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
    builds.link(_data(request), project, build_id, me.user.id, row.id)


@router.post("/builds/{build_id}/merge", status_code=status.HTTP_204_NO_CONTENT)
def merge_build(
    build_id: str,
    body: MergeIn,
    request: Request,
    project: Active,
    me: AdminUser,
    db: DbSession,
) -> None:
    builds.merge(_data(request), project, build_id, body.version)
    audit.record(db, me.user.username, "studio.build.merge", build_id)


@router.post("/builds/{build_id}/retry", status_code=status.HTTP_204_NO_CONTENT)
def retry_build(
    build_id: str, request: Request, project: Active, me: AdminUser, db: DbSession
) -> None:
    """Let agents work on a branch that was blocked for failing its tests."""
    builds.retry(_data(request), project, build_id)
    audit.record(db, me.user.username, "studio.build.retry", build_id)


@router.delete("/builds/{build_id}", status_code=status.HTTP_204_NO_CONTENT)
def discard_build(
    build_id: str, request: Request, project: Active, me: AdminUser, db: DbSession
) -> None:
    builds.discard(_data(request), project, build_id)
    audit.record(db, me.user.username, "studio.build.discard", build_id)


# ---------------------------------------------------------------------------------------- play


class RunGame(BaseModel):
    kind: Literal["game", "build", "tests", "simulate", "export", "install"] = "game"
    preset: str = Field(default="", max_length=200)
    build: str | None = Field(default=None, max_length=32)
    confirm: str | None = Field(default=None, max_length=64)


class ShotNote(BaseModel):
    shot: str = Field(max_length=64)
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    text: str = Field(min_length=1, max_length=2000)
    build: str | None = Field(default=None, max_length=32)


@router.get("/play")
def play_status(request: Request, project: Active) -> dict:
    return play.status(_data(request), project)


@router.post("/play")
def run_game(
    body: RunGame, request: Request, project: Active, me: AdminUser, db: DbSession
) -> dict:
    """`confirm` is set in the answer when a person has to agree to run the branch first."""
    # A call with an MCP token has no browser session, so it can't agree for the person.
    person = bool(me.session.token_hash)
    ask = play.start(
        _data(request), project, body.kind, body.build, body.confirm, person, body.preset
    )
    if not ask:
        audit.record(db, me.user.username, f"studio.play.{body.kind}", body.build or project.name)
    return {"confirm": ask}


class Unattended(BaseModel):
    on: bool


@router.put("/play/unattended", status_code=status.HTTP_204_NO_CONTENT)
def set_unattended(
    body: Unattended, request: Request, project: Active, me: AdminUser, db: DbSession
) -> None:
    """Whether agents may run the open game without asking. Only a person in the browser sets it."""
    if body.on and not me.session.token_hash:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "A person turns this on, in Apollo")
    play.set_unattended(_data(request), project.name, body.on)
    audit.record(
        db, me.user.username, f"studio.play.unattended.{'on' if body.on else 'off'}", project.name
    )


@router.post("/play/stop", status_code=status.HTTP_204_NO_CONTENT)
def stop_game(request: Request) -> None:
    play.stop(_data(request))


@router.post("/play/shots")
def take_shot(request: Request, project: Active) -> dict:
    return play.screenshot(_data(request), project)


@router.get("/play/shots/{name}", response_class=FileResponse)
def get_shot(name: str, project: Active) -> FileResponse:
    return _file(play.shot(project, name))


@router.post("/play/notes", status_code=status.HTTP_201_CREATED)
def add_shot_note(body: ShotNote, request: Request, project: Active, me: AdminUser) -> dict:
    """A note on a picture. On a branch it goes to the branch's task, otherwise it is a new one."""
    path = play.shot(project, body.shot)
    if not path or not path.is_file():
        raise ValueError("That picture is gone")
    text = body.text.strip()
    note = {"shot": body.shot, "x": body.x, "y": body.y, "text": text}
    build = builds.get(_data(request), project, body.build) if body.build else None
    if build:
        task = overview.add_note(project, build["task_id"], note)
    else:
        task = overview.add_task(project, text[:200], note)
    chat = build["conversations"].get(str(me.user.id)) if build else None
    return {"task": task, "conversation_id": chat, "path": str(path)}


# ------------------------------------------------------------------------------ assets, reviews


class AssetIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    category: Category = "prop"
    engine: Engine = "godot"
    brief: str = Field(default="", max_length=4000)


class RunIn(BaseModel):
    pipeline: str = "prop-3d"
    params: dict[str, Any] = {}
    from_version: str | None = None
    from_stage: str | None = None  # keep from_version's stages before this one
    until: str | None = None  # a workflow: run this node and what feeds it, no more
    node: str | None = None  # the same, and make this node's outputs again
    allow_remote: bool = False


class VersionIn(BaseModel):
    version: str


class DecisionIn(BaseModel):
    version: str
    stage: str
    approve: bool
    note: str = Field(default="", max_length=2000)


class FolderIn(BaseModel):
    to: str = Field(max_length=4000)
    version: str | None = None


class RobloxIn(FolderIn):
    kind: Literal["prop", "character", "accessory"] | None = None
    height_studs: float | None = Field(default=None, ge=0.05, le=2048)


class DisclosureIn(FolderIn):
    format: Literal["both", "json", "md"] = "both"


def _folder(value: str) -> str:
    if not Path(value.strip()).expanduser().is_absolute():
        raise ValueError("Give an absolute destination folder")
    return value.strip()


@router.get("/assets")
def list_assets(project: Active) -> dict:
    return assets.list_assets(project)


@router.post("/assets", status_code=status.HTTP_201_CREATED)
def create_asset(body: AssetIn, project: Active, me: AdminUser, db: DbSession) -> dict:
    record = assets.create(project, body.name.strip(), body.category, body.engine, body.brief)
    audit.record(db, me.user.username, "studio.asset.create", record["id"])
    return record


@router.get("/preview/latest")
def preview_latest(project: Active) -> dict:
    return preview.latest(project)


@router.get("/preview/files")
def preview_files(asset: str, version: str, project: Active) -> dict:
    assets.check(assets.ASSET_ID, asset, "asset id")
    assets.check(assets.VERSION, version, "version")
    return preview.files(project, asset, version)


@router.get("/preview/blender", response_class=Response)
def preview_blender(project: Active) -> Response:
    """The newest build script's picture as a PNG. 404 when none ran lately."""
    image = preview.build_picture(project)
    if image is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No build picture yet")
    return Response(image, media_type="image/png", headers={"Cache-Control": "no-store"})


@router.get("/assets/{asset_id}")
def show_asset(asset_id: str, project: Active) -> dict:
    return assets.show(project, asset_id)


@router.get("/assets/{asset_id}/versions/{version}")
def show_version(asset_id: str, version: str, project: Active) -> dict:
    return assets.show(project, asset_id, version)


@router.get("/assets/{asset_id}/versions/{version}/workflow")
def version_workflow(asset_id: str, version: str, project: Active) -> dict:
    return {"workflow": assets.version_workflow(project, asset_id, version)}


@router.get("/assets/{asset_id}/versions/{version}/file")
def asset_file(asset_id: str, version: str, path: str, project: Active) -> FileResponse:
    return _file(assets.version_file(project, asset_id, version, path))


@router.delete("/assets/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_asset(asset_id: str, project: Active, me: AdminUser, db: DbSession, runs: Runs) -> None:
    assets.check(assets.ASSET_ID, asset_id, "asset id")
    busy = [r for r in runs.all() if r["status"] in ACTIVE and asset_id in r["args"]]
    if busy:
        raise HTTPException(status.HTTP_409_CONFLICT, "Stop this asset's runs first")
    run_json(project, "asset", "delete", asset_id, "--yes")
    audit.record(db, me.user.username, "studio.asset.delete", asset_id)


def _person_opts_in(me: AdminUser) -> None:
    """Sending prompts or pictures to a remote service, maybe a paid one, is a person's choice."""
    if not me.session.token_hash:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "A person opts in to remote services")


@router.post("/assets/{asset_id}/run")
def run_asset(
    asset_id: str, body: RunIn, project: Active, runs: Runs, me: AdminUser, db: DbSession
) -> dict:
    if body.allow_remote:
        _person_opts_in(me)
    run = assets.start_run(
        runs,
        project,
        asset_id,
        body.pipeline,
        body.params,
        body.from_version,
        body.allow_remote,
        from_stage=body.from_stage,
        until=body.until,
        node=body.node,
    )
    action = "studio.asset.run_remote" if body.allow_remote else "studio.asset.run"
    audit.record(db, me.user.username, action, f"{asset_id} {body.pipeline}")
    return run


@router.post("/assets/{asset_id}/resume")
def resume_asset(asset_id: str, body: VersionIn, project: Active, runs: Runs) -> dict:
    return assets.resume(runs, project, asset_id, body.version)


class StageIn(BaseModel):
    stage: str


@router.post("/assets/{asset_id}/forget")
def forget_stage(
    asset_id: str, body: StageIn, project: Active, me: AdminUser, db: DbSession
) -> dict:
    """The next run makes this workflow node again instead of reusing it."""
    assets.forget(project, asset_id, body.stage)
    audit.record(db, me.user.username, "studio.asset.forget", f"{asset_id} {body.stage}")
    return {"ok": True}


@router.post("/assets/{asset_id}/decide")
def decide_gate(
    asset_id: str, body: DecisionIn, project: Active, runs: Runs, me: AdminUser, db: DbSession
) -> dict:
    """Record the decision. Approving the last waiting gate carries the run on (`run`)."""
    # A call with an MCP token has no browser session. It may reject a script, never approve one.
    if body.approve and assets.person_only(body.stage) and not me.session.token_hash:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "A person approves a change script or a download, in the web app",
        )
    out = assets.decide(project, asset_id, body.version, body.stage, body.approve, body.note)
    action = "studio.gate.approve" if body.approve else "studio.gate.reject"
    audit.record(db, me.user.username, action, f"{asset_id}/{body.version}/{body.stage}")
    if body.approve:
        out["run"] = assets.continue_after_gates(runs, project, asset_id, body.version)
    return out


class NoteIn(BaseModel):
    version: str
    text: str = Field(min_length=1, max_length=4000)
    point: list[float] | None = Field(default=None, min_length=3, max_length=3)
    detail: dict[str, Any] | None = None
    """What the pin hit and where it was seen from: normal, object, material, camera."""


class ReplyIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class NoteStatusIn(BaseModel):
    status: str


@router.get("/assets/{asset_id}/notes")
def get_notes(asset_id: str, project: Active) -> list:
    """The change requests pinned on an asset, with whether each was acted on."""
    return assets.notes(project, asset_id)


@router.post("/assets/{asset_id}/notes", status_code=status.HTTP_201_CREATED)
def add_note(asset_id: str, body: NoteIn, project: Active, me: AdminUser) -> dict:
    return assets.add_note(
        project,
        asset_id,
        body.version,
        body.text,
        body.point,
        me.user.username,
        body.detail,
    )


@router.post("/assets/{asset_id}/notes/{note_id}/reply")
def reply_note(asset_id: str, note_id: str, body: ReplyIn, project: Active, me: AdminUser) -> dict:
    return assets.reply_note(project, asset_id, note_id, body.text, me.user.username)


@router.put("/assets/{asset_id}/notes/{note_id}")
def set_note(
    asset_id: str, note_id: str, body: NoteStatusIn, project: Active, me: AdminUser
) -> dict:
    return assets.set_note(project, asset_id, note_id, body.status)


class ConversationIn(BaseModel):
    conversation_id: str = Field(min_length=1, max_length=32)


@router.get("/assets/{asset_id}/conversation")
def get_conversation(
    asset_id: str, request: Request, project: Active, me: AdminUser, db: DbSession
) -> dict:
    """The signed-in user's chat about an asset, and what asset chats have cost so far."""
    data = _data(request)
    return {
        "conversation_id": conversations.get(db, data, me.user.id, project.name, asset_id),
        "estimate": conversations.estimate(db, data),
    }


@router.put("/assets/{asset_id}/conversation", status_code=status.HTTP_204_NO_CONTENT)
def set_conversation(
    asset_id: str,
    body: ConversationIn,
    request: Request,
    project: Active,
    me: AdminUser,
    db: DbSession,
) -> None:
    conversations.keep(db, _data(request), me.user.id, project.name, asset_id, body.conversation_id)


# ------------------------------------------------------------------ checks, files, pictures
# These names differ from the assistant's tools: over MCP a route would hide a tool of its name.


class CheckIn(BaseModel):
    kind: Literal["views", "uv", "print", "fidelity", "motion", "gltf"]
    process: Literal["fdm", "resin"] = "fdm"
    azimuth: float = Field(default=0, ge=-180, le=180)
    elevation: float = Field(default=0, ge=-90, le=90)
    height_mm: float | None = Field(default=None, gt=0, le=5000)
    parts: int | None = Field(default=None, ge=1, le=100)
    brim_mm: float | None = Field(default=None, ge=0, le=20)
    supports: bool = False
    against_version: str | None = Field(default=None, pattern=r"^v\d{4,}$")
    slice: bool = False
    assembly: list[str] = Field(default=[], max_length=20, description="asset-id/v0001")


class DetailsIn(BaseModel):
    name: str | None = Field(default=None, max_length=200)
    category: str | None = None
    brief: str | None = Field(default=None, max_length=4000)
    tags: list[str] | None = Field(default=None, max_length=30)
    kind: str | None = None
    target: str | None = None
    tier: str | None = None
    style: str | None = Field(default=None, max_length=400)


class DefaultsIn(BaseModel):
    target: str | None = None
    tier: str | None = None
    style: str | None = Field(default=None, max_length=400)


class VariationIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    change: str = Field(default="", max_length=4000)


class VariationsIn(BaseModel):
    version: str
    variations: list[VariationIn] = Field(min_length=1, max_length=12)
    copy_notes: bool = True


class BatchItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    category: Category = "prop"
    brief: str = Field(default="", max_length=4000)
    method: Literal["scripted", "marketplace", "ai", "geometry-nodes"] = "scripted"


class BatchIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    items: list[BatchItemIn] = Field(min_length=1, max_length=50)
    target: str | None = None
    tier: str | None = None
    style: str | None = Field(default=None, max_length=400)
    palette: str | None = Field(default=None, max_length=2000)
    engine: str = "godot"


class CouponIn(BaseModel):
    shape: Literal["diamond", "round"] = "diamond"
    peg_mm: float | None = Field(default=None, ge=1, le=20)
    depth_mm: float | None = Field(default=None, ge=1, le=20)
    clear_mm: list[float] = Field(default=[], max_length=8)
    chamfer_mm: float | None = Field(default=None, ge=0, le=3)


class ConvertIn(BaseModel):
    format: Literal[
        "glb",
        "fbx",
        "usdz",
        "stl",
        "stl-parts",
        "3mf",
        "stl-flat",
        "coupon",
        "lods",
        "web",
        "meshopt",
        "ktx2",
        "blend",
        "bundle",
    ]
    formats: list[str] = Field(default=[], max_length=14, description="For bundle")
    coupon: CouponIn | None = None
    max_texture: int | None = Field(
        default=None, ge=64, le=8192, description="For web: no texture larger than this, in pixels"
    )


class ProjectionIn(BaseModel):
    azimuth: float = Field(default=0, ge=-180, le=180)
    elevation: float = Field(default=0, ge=-90, le=90)


class ReferenceIn(BaseModel):
    path: str = Field(min_length=1, max_length=4000)


class ModelImportIn(BaseModel):
    path: str = Field(min_length=1, max_length=1000)
    name: str = Field(min_length=1, max_length=200)
    category: Category = "prop"


class CopyIn(BaseModel):
    version: str
    name: str = Field(min_length=1, max_length=200)


class FinishesIn(BaseModel):
    version: str
    finishes: list[dict[str, Any]] = Field(min_length=1, max_length=16)


@router.post("/assets/{asset_id}/versions/{version}/check")
def run_check(asset_id: str, version: str, body: CheckIn, project: Active) -> dict:
    """Render or measure a version. The version itself is not touched."""
    options = {
        "height_mm": body.height_mm,
        "parts": body.parts,
        "brim_mm": body.brim_mm,
        "supports": body.supports,
        "against_version": body.against_version,
        "slice": body.slice,
        "assembly": body.assembly,
    }
    out = assets.check_version(
        project, asset_id, version, body.kind, body.process, body.azimuth, body.elevation, options
    )
    root = (project.library / asset_id / "reviews" / version).resolve()
    out["images"] = [Path(p).resolve().relative_to(root).as_posix() for p in out["images"]]
    return out


@router.post("/assets/{asset_id}/versions/{version}/projection")
def put_picture_on_model(
    asset_id: str, version: str, body: ProjectionIn, project: Active, runs: Runs
) -> dict:
    """The reference picture's detail on the model, as a new version."""
    return assets.project_photo(runs, project, asset_id, version, body.azimuth, body.elevation)


@router.get("/assets/{asset_id}/versions/{version}/made")
def version_made(asset_id: str, version: str, project: Active) -> dict:
    """The files already converted from a version, and its last check reports."""
    return assets.made(project, asset_id, version)


@router.put("/assets/{asset_id}/details")
def put_asset_details(asset_id: str, body: DetailsIn, project: Active) -> dict:
    """Name, category, tags, brief, and what it is for. Only what is sent changes."""
    return assets.set_details(project, asset_id, body.model_dump(exclude_unset=True))


@router.get("/asset-defaults")
def get_asset_defaults(project: Active) -> dict:
    return assets.defaults(project)


@router.put("/asset-defaults")
def put_asset_defaults(body: DefaultsIn, project: Active) -> dict:
    return assets.defaults(project, body.model_dump(exclude_unset=True))


@router.post("/assets/{asset_id}/variations")
def add_variations(
    asset_id: str,
    body: VariationsIn,
    project: Active,
    runs: Runs,
    me: AdminUser,
    db: DbSession,
) -> list:
    """New assets copied from a version, each with what to change pinned as a note."""
    wanted = [v.model_dump() for v in body.variations]
    out = assets.make_variations(runs, project, asset_id, body.version, wanted, body.copy_notes)
    audit.record(db, me.user.username, "studio.asset.variations", f"{asset_id} {len(out)}")
    return out


@router.get("/batches")
def list_batches(project: Active) -> list:
    return assets.batches(project)


@router.post("/batches", status_code=status.HTTP_201_CREATED)
def add_batch(body: BatchIn, project: Active, me: AdminUser, db: DbSession) -> dict:
    """Create the assets of a list, with a shared look. Nothing is built yet."""
    out = assets.new_batch(project, body.model_dump(exclude_none=True))
    audit.record(db, me.user.username, "studio.batch.create", out["id"])
    return out


@router.get("/batches/{batch_id}")
def read_batch(batch_id: str, project: Active) -> dict:
    return assets.batch(project, batch_id)


@router.get("/assets/{asset_id}/versions/{version}/review")
def review_file(asset_id: str, version: str, path: str, project: Active) -> FileResponse:
    return _file(assets.made_file(project, asset_id, version, "reviews", path))


@router.post("/assets/{asset_id}/versions/{version}/convert")
def convert_version(
    asset_id: str, version: str, body: ConvertIn, project: Active, me: AdminUser, db: DbSession
) -> dict:
    """Write a version in another format. Returns the file's name, for `output_file`."""
    coupon = body.coupon.model_dump() if body.coupon else None
    out = assets.convert(
        project,
        asset_id,
        version,
        body.format,
        body.formats,
        coupon=coupon,
        max_texture=body.max_texture,
    )
    audit.record(db, me.user.username, "studio.asset.convert", f"{asset_id} {body.format}")
    return out | {"name": Path(out["path"]).name}


# Opens a port on the local network: only a person does, never an agent.
@router.post("/assets/{asset_id}/versions/{version}/phone", openapi_extra={"x-mcp": False})
def share_with_phone(
    asset_id: str, version: str, project: Active, me: AdminUser, db: DbSession
) -> dict:
    """A link and QR code to see this version in AR on a phone on the same network."""
    if not me.session.token_hash:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "A person shares with a phone")
    out = assets.phone_link(project, asset_id, version)
    audit.record(db, me.user.username, "studio.phone.share", f"{asset_id}/{version}")
    return out


@router.delete("/phone", status_code=status.HTTP_204_NO_CONTENT, openapi_extra={"x-mcp": False})
def stop_phone_share(me: AdminUser) -> None:
    """Forget the phone link and close its port."""
    phone.SHARE.stop()


@router.get("/assets/{asset_id}/versions/{version}/output")
def output_file(asset_id: str, version: str, path: str, project: Active) -> FileResponse:
    found = assets.made_file(project, asset_id, version, "outputs", path)
    response = _file(found)
    response.headers["Content-Disposition"] = f'attachment; filename="{found.name}"'
    return response


@router.get("/assets/{asset_id}/reference")
def get_reference(asset_id: str, project: Active) -> FileResponse:
    return _file(assets.reference(project, asset_id))


@router.put("/assets/{asset_id}/reference")
def put_reference(asset_id: str, body: ReferenceIn, project: Active) -> dict:
    """Make an uploaded picture what the asset should look like."""
    source = Path(body.path).resolve()
    if not source.is_relative_to(project.uploads.resolve()):
        raise ValueError("Upload the picture first")
    return assets.set_reference(project, asset_id, source)


@router.get("/assets/{asset_id}/notes/{note_id}/shot")
def get_note_shot(
    asset_id: str, note_id: str, project: Active, closeup: bool = False
) -> FileResponse:
    return _file(assets.note_shot(project, asset_id, note_id, closeup))


@router.put("/assets/{asset_id}/notes/{note_id}/shot")
def put_note_shot(
    asset_id: str, note_id: str, body: ReferenceIn, project: Active, closeup: bool = False
) -> dict:
    """Keep the uploaded screenshot of the view a note was written from."""
    source = Path(body.path).resolve()
    if not source.is_relative_to(project.uploads.resolve()) or source.suffix != ".png":
        raise ValueError("Upload the screenshot first")
    try:
        return assets.set_note_shot(project, asset_id, note_id, source, closeup)
    finally:
        source.unlink(missing_ok=True)


@router.get("/project-models")
def scan_project_models(project: Active) -> list:
    """GLB files in the project folder that can become assets."""
    return assets.project_models(project)


@router.post("/project-models")
def import_model_file(
    body: ModelImportIn, project: Active, runs: Runs, me: AdminUser, db: DbSession
) -> dict:
    out = assets.import_model(runs, project, body.path, body.name.strip(), body.category)
    audit.record(db, me.user.username, "studio.asset.create", out["asset_id"])
    return out


class MarketKeyIn(BaseModel):
    key: str = Field(max_length=500)


class MarketModelIn(BaseModel):
    model_id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=200)
    category: str = "prop"


@router.get("/market")
def market_state(runs: Runs) -> list:
    """Sketchfab and Poly Pizza: whether each has a key. Never the key."""
    return market_keys.state(runs.data_dir)


# A person's key: typed by them in the web app, never set by an agent.
@router.put("/market/{source}/key", openapi_extra={"x-mcp": False})
def put_market_key(
    source: str, body: MarketKeyIn, runs: Runs, me: AdminUser, db: DbSession
) -> list:
    """Keep or (when empty) forget the key for one marketplace."""
    if not me.session.token_hash:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "A person enters keys, in the web app")
    market_keys.save(runs.data_dir, source, body.key)
    audit.record(db, me.user.username, "studio.market.key", source[:40])
    return market_keys.state(runs.data_dir)


@router.get("/market/{source}/search")
def search_market(source: str, query: str, project: Active, runs: Runs) -> list:
    return assets.search_market(runs.data_dir, project, source, query)


@router.post("/market/{source}/models")
def add_market_model(
    source: str, body: MarketModelIn, project: Active, runs: Runs, me: AdminUser, db: DbSession
) -> dict:
    """Make an asset from a marketplace model. A person approves the download on its page."""
    name = body.name.strip()
    out = assets.from_market(runs, project, source, body.model_id, name, body.category)
    audit.record(db, me.user.username, "studio.asset.create", out["asset_id"])
    return out


@router.post("/assets/{asset_id}/duplicate")
def duplicate_asset(
    asset_id: str, body: CopyIn, project: Active, runs: Runs, me: AdminUser, db: DbSession
) -> dict:
    """A new asset that starts as a copy of one version."""
    out = assets.duplicate(runs, project, asset_id, body.version, body.name.strip())
    audit.record(db, me.user.username, "studio.asset.create", out["asset_id"])
    return out


@router.post("/assets/{asset_id}/finishes")
def finish_variants(asset_id: str, body: FinishesIn, project: Active, runs: Runs) -> dict:
    """A new version with colour finishes the viewer and games can switch between."""
    return assets.finishes(runs, project, asset_id, body.version, body.finishes)


@router.post("/assets/{asset_id}/export")
def export_asset(
    asset_id: str, body: FolderIn, project: Active, me: AdminUser, db: DbSession
) -> dict:
    """Copy a package into a chosen folder. The pipeline never overwrites."""
    args = [assets.check(assets.ASSET_ID, asset_id, "asset id"), f"--to={_folder(body.to)}"]
    if body.version:
        args.append(f"--version={assets.check(assets.VERSION, body.version, 'version')}")
    out = run_json(project, "asset", "export", *args)
    audit.record(db, me.user.username, "studio.asset.export", f"{asset_id} to {body.to}"[:500])
    return out


@router.post("/assets/{asset_id}/publish")
def publish_asset(
    asset_id: str, body: VersionIn | None, project: Active, me: AdminUser, db: DbSession
) -> dict:
    """Add a version's package to the game folder, replacing only what Apollo wrote."""
    args = [assets.check(assets.ASSET_ID, asset_id, "asset id")]
    if body:
        args.append(f"--version={assets.check(assets.VERSION, body.version, 'version')}")
    out = run_json(project, "asset", "publish", *args)
    audit.record(db, me.user.username, "studio.asset.publish", asset_id)
    return out


@router.post("/assets/{asset_id}/roblox")
def export_roblox(
    asset_id: str, body: RobloxIn, project: Active, me: AdminUser, db: DbSession
) -> dict:
    """Write a Roblox-ready copy of a package into a chosen folder, with its checks."""
    args = [assets.check(assets.ASSET_ID, asset_id, "asset id"), f"--to={_folder(body.to)}"]
    if body.version:
        args.append(f"--version={assets.check(assets.VERSION, body.version, 'version')}")
    if body.kind:
        args.append(f"--kind={body.kind}")
    if body.height_studs is not None:
        args.append(f"--height-studs={body.height_studs}")
    out = run_json(project, "asset", "roblox", *args, timeout=900)
    audit.record(db, me.user.username, "studio.asset.roblox", f"{asset_id} to {body.to}"[:500])
    return out


@router.post("/assets/{asset_id}/disclosure")
def disclosure(asset_id: str, body: DisclosureIn, project: Active) -> dict:
    """Write the Steam AI-content disclosure report into a chosen folder."""
    args = [
        assets.check(assets.ASSET_ID, asset_id, "asset id"),
        f"--to={_folder(body.to)}",
        f"--format={body.format}",
    ]
    if body.version:
        args.append(f"--version={assets.check(assets.VERSION, body.version, 'version')}")
    return run_json(project, "asset", "disclosure", *args)


@router.get("/reviews")
def reviews(project: Active) -> dict:
    """Every approval gate waiting for a decision."""
    return run_json(project, "asset", "approvals", "--all")


class WorkflowIn(BaseModel):
    workflow: dict[str, Any]
    new: bool = False  # refuse to write over a saved one


class WorkflowRunIn(BaseModel):
    asset_id: str
    inputs: dict[str, str] = {}
    until: str | None = None  # run this node and what feeds it, no more
    allow_remote: bool = False


class WorkflowPlanIn(BaseModel):
    workflow: dict[str, Any]
    allow_remote: bool = False


class AssetRunIn(BaseModel):
    inputs: dict[str, str] = {}
    until: str | None = None
    allow_remote: bool = False


@router.get("/assets/{asset_id}/workflow")
def asset_workflow(asset_id: str, project: Active, version: str = "") -> dict:
    return workflows.of_asset(project, asset_id, version or None)


@router.put("/assets/{asset_id}/workflow")
def save_asset_workflow(
    asset_id: str, body: WorkflowIn, project: Active, me: AdminUser, db: DbSession
) -> dict:
    saved = workflows.save_of_asset(project, asset_id, body.workflow)
    audit.record(db, me.user.username, "studio.asset.workflow.save", asset_id)
    return saved


@router.post("/assets/{asset_id}/workflow/run")
def run_asset_workflow(
    asset_id: str, body: AssetRunIn, project: Active, runs: Runs, me: AdminUser, db: DbSession
) -> dict:
    if body.allow_remote:
        _person_opts_in(me)
    run = workflows.run_of_asset(
        runs, project, asset_id, body.inputs, body.until, body.allow_remote
    )
    action = "studio.asset.run_remote" if body.allow_remote else "studio.asset.run"
    audit.record(db, me.user.username, action, f"{asset_id} workflow")
    return run


@router.get("/workflows")
def list_workflows(project: Active) -> dict:
    return {"workflows": workflows.listing(project)}


@router.get("/workflow-types")
def workflow_types(project: Active) -> dict:
    return {"types": workflows.types(project)}


class PackApprovalIn(BaseModel):
    hash: str = Field(pattern="^[0-9a-f]{64}$")


@router.get("/node-packs")
def list_node_packs(project: Active) -> dict:
    return {"packs": workflows.node_packs(project)}


# A node pack is code that runs with the person's rights: only a person approves it.
@router.post("/node-packs/{name}/approve", openapi_extra={"x-mcp": False})
def approve_node_pack(
    name: str, body: PackApprovalIn, project: Active, me: AdminUser, db: DbSession
) -> dict:
    if not me.session.token_hash:
        raise HTTPException(403, "A person approves a node pack, in the web app")
    pack = workflows.approve_pack(project, name, body.hash)
    audit.record(db, me.user.username, "studio.nodes.approve", f"{name} {body.hash[:12]}")
    return pack


@router.post("/node-packs/{name}/revoke")
def revoke_node_pack(name: str, project: Active, me: AdminUser, db: DbSession) -> dict:
    pack = workflows.revoke_pack(project, name)
    audit.record(db, me.user.username, "studio.nodes.revoke", name)
    return pack


@router.get("/workflow-templates")
def workflow_templates(project: Active) -> dict:
    return {"templates": workflows.templates(project)}


@router.get("/workflow-templates/{template_id}")
def workflow_template(
    template_id: str,
    project: Active,
    category: str = "",
    kind: str = "",
    target: str = "",
    tier: str = "",
) -> dict:
    asset = {"category": category, "kind": kind, "target": target, "tier": tier}
    return {"workflow": workflows.template(project, template_id, asset)}


@router.post("/workflow-plan")
def plan_workflow(body: WorkflowPlanIn, project: Active) -> dict:
    """Which provider does each node, and does it fit this machine. Runs nothing."""
    return workflows.plan(project, body.workflow, body.allow_remote)


@router.post("/workflow-check")
def check_workflow(body: WorkflowIn, project: Active) -> dict:
    return {"problem": workflows.problem(project, body.workflow)}


@router.get("/workflows/{workflow_id}")
def get_workflow(workflow_id: str, project: Active) -> dict:
    return workflows.read(project, workflow_id)


@router.put("/workflows/{workflow_id}")
def save_workflow(
    workflow_id: str, body: WorkflowIn, project: Active, me: AdminUser, db: DbSession
) -> dict:
    saved = workflows.save(project, workflow_id, body.workflow, body.new)
    audit.record(db, me.user.username, "studio.workflow.save", workflow_id)
    return saved


@router.delete("/workflows/{workflow_id}")
def delete_workflow(workflow_id: str, project: Active, me: AdminUser, db: DbSession) -> dict:
    workflows.delete(project, workflow_id)
    audit.record(db, me.user.username, "studio.workflow.delete", workflow_id)
    return {"ok": True}


@router.post("/workflows/{workflow_id}/run")
def run_workflow(
    workflow_id: str,
    body: WorkflowRunIn,
    project: Active,
    runs: Runs,
    me: AdminUser,
    db: DbSession,
) -> dict:
    if body.allow_remote:
        _person_opts_in(me)
    run = workflows.run(
        runs,
        project,
        workflow_id,
        body.asset_id,
        body.inputs,
        body.until,
        body.allow_remote,
    )
    action = "studio.workflow.run_remote" if body.allow_remote else "studio.workflow.run"
    audit.record(db, me.user.username, action, f"{body.asset_id} {workflow_id}")
    return run


@router.get("/pipelines")
def pipelines(project: Active) -> list:
    return run_json(project, "pipeline", "list")


class PlanIn(BaseModel):
    pipeline: str
    params: dict[str, Any] = {}


@router.post("/plan")
def plan(body: PlanIn, project: Active) -> dict:
    """Which provider does each stage, and does it fit this machine. Runs nothing."""
    past = assets.past_minutes(project, body.pipeline)
    return assets.plan(project, body.pipeline, body.params) | {"past_minutes": past}


# ------------------------------------------------------------------------ providers, connected

_providers: dict[str, tuple[float, dict]] = {}


@router.get("/providers")
def providers(project: Active, refresh: bool = False) -> dict:
    cached = _providers.get(project.name)
    if refresh or cached is None or time.monotonic() - cached[0] > 30:
        cached = (time.monotonic(), run_json(project, "provider", "list"))
        _providers[project.name] = cached
    return cached[1]


@router.post("/providers/{provider_id}/install")
def install_provider(
    provider_id: str, project: Active, runs: Runs, me: AdminUser, db: DbSession
) -> dict:
    assets.check(assets.PIPELINE, provider_id, "provider id")
    run = runs.start(project, ["provider", "install", provider_id], ["provider", "install"])
    _providers.clear()
    audit.record(db, me.user.username, "studio.provider.install", provider_id)
    return run


@router.get("/addons")
def addons(project: Active) -> list:
    """Installed add-ons and their tools. Run one with the prop-3d pipeline, source "addon"."""
    return run_json(project, "addon", "list")


class AddOnIn(BaseModel):
    source: str = Field(min_length=1, max_length=500)
    confirm: bool = False


# An add-on runs other people's code: a person reads the plan and installs it, never an agent.
@router.post("/addons", openapi_extra={"x-mcp": False})
def add_addon(body: AddOnIn, project: Active, me: AdminUser, db: DbSession) -> dict:
    """The install plan; with confirm, install it."""
    if body.source.startswith("-"):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "That is not a repository address"
        )
    # cloning, and an add-on's own setup, take longer than an ordinary question
    done = run_json(
        project,
        "addon",
        "add",
        body.source,
        *(["--yes"] if body.confirm else []),
        timeout=1900 if body.confirm else 600,
    )
    if body.confirm:
        _providers.clear()
        audit.record(db, me.user.username, "studio.addon.add", body.source[:200])
    return done


@router.post("/addons/{addon_id}/remove")
def remove_addon(addon_id: str, project: Active, me: AdminUser, db: DbSession) -> dict:
    assets.check(assets.PIPELINE, addon_id, "add-on id")
    done = run_json(project, "addon", "remove", addon_id)
    _providers.clear()
    audit.record(db, me.user.username, "studio.addon.remove", addon_id)
    return done


@router.get("/blender-helpers")
def blender_helpers(project: Active) -> dict:
    """The Blender helper scripts: what each does, its mode and how to run it."""
    return run_json(project, "blender-helpers")


@router.get("/components")
def components(project: Active) -> list:
    return run_json(project, "component", "list")


@router.post("/components/{component_id}/install")
def install_component(
    component_id: str, project: Active, runs: Runs, me: AdminUser, db: DbSession
) -> dict:
    assets.check(assets.PIPELINE, component_id, "component id")
    # The studio's dialog showed the size, source and licence: that is the consent --yes records.
    args = ["component", "install", component_id, "--yes"]
    run = runs.start(project, args, ["component", "install"])
    _providers.clear()
    audit.record(db, me.user.username, "studio.component.install", component_id)
    return run


class AgreeIn(BaseModel):
    country: str = Field(min_length=2, max_length=2, pattern="^[A-Za-z]{2}$")


# A licence warning is approved by a person in the web app, never by an agent on their behalf.
@router.post("/components/{component_id}/accept", openapi_extra={"x-mcp": False})
def accept_component(
    component_id: str, body: AgreeIn, project: Active, me: AdminUser, db: DbSession
) -> dict:
    """Record that this user agreed to a model's licence from the country they declare."""
    assets.check(assets.PIPELINE, component_id, "component id")
    done = run_json(
        project, "component", "accept", component_id, f"--country={body.country}", "--yes"
    )
    _providers.clear()
    where = f"{component_id} from {body.country.upper()}"
    audit.record(db, me.user.username, "studio.component.accept", where)
    return done["component"]


@router.post("/components/{component_id}/revoke")
def revoke_component(component_id: str, project: Active, me: AdminUser, db: DbSession) -> dict:
    assets.check(assets.PIPELINE, component_id, "component id")
    done = run_json(project, "component", "revoke", component_id)
    _providers.clear()
    audit.record(db, me.user.username, "studio.component.revoke", component_id)
    return done["component"]


@router.post("/components/{component_id}/remove")
def remove_component(component_id: str, project: Active, me: AdminUser, db: DbSession) -> dict:
    assets.check(assets.PIPELINE, component_id, "component id")
    done = run_json(project, "component", "remove", component_id, "--yes")
    _providers.clear()
    audit.record(db, me.user.username, "studio.component.remove", component_id)
    return done["component"]


@router.get("/connected")
def get_connected(project: Active) -> list:
    return connected.integrations()


# ------------------------------------------------------------------------------ commands, runs


class CommandIn(BaseModel):
    command: list[str]
    values: dict[str, str | bool] = {}


@router.get("/commands")
def get_commands(project: Active, refresh: bool = False) -> dict:
    return commands.tree(project, refresh)


@router.post("/runs")
def start_command(
    body: CommandIn, project: Active, runs: Runs, me: AdminUser, db: DbSession
) -> dict:
    if body.values.get("allow_remote"):
        _person_opts_in(me)
    run = assets.start_command(runs, project, body.command, body.values)
    audit.record(db, me.user.username, "studio.command.run", run["title"][:200])
    return run


@router.get("/runs")
def list_runs(project: Active, runs: Runs, limit: int = 100) -> list:
    return [r for r in runs.all() if r["project"] == project.name][: max(1, min(limit, 500))]


def _run(runs: RunStore, run_id: str) -> dict:
    run = runs.get(run_id)
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such run")
    return run


@router.get("/runs/{run_id}")
def get_run(run_id: str, runs: Runs) -> dict:
    run = _run(runs, run_id)
    return {"run": runs.with_progress(run), "outputs": runs.outputs(run)}


@router.post("/runs/{run_id}/cancel")
def cancel_run(run_id: str, runs: Runs, me: AdminUser, db: DbSession) -> dict:
    run = runs.cancel(run_id)
    if run is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "That run has already ended")
    audit.record(db, me.user.username, "studio.run.cancel", run["title"][:200])
    return run


@router.post("/runs/{run_id}/run-now")
def run_now(run_id: str, runs: Runs) -> dict:
    run = runs.run_now(run_id)
    if run is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "That run isn't waiting")
    return run


@router.get("/runs/{run_id}/log", openapi_extra={"x-mcp": False})
async def stream_log(run_id: str, request: Request, runs: Runs) -> StreamingResponse:
    """Server-Sent Events: `log` (text as it is written), then `status` (the run)."""
    _run(runs, run_id)

    async def events() -> AsyncIterator[str]:
        offset = 0
        last = None
        while not await request.is_disconnected():
            run = runs.get(run_id)
            try:
                with runs.log_path(run_id).open("rb") as log:
                    log.seek(offset)
                    chunk = log.read(256 * 1024)
            except OSError:
                chunk = b""
            if chunk:
                offset += len(chunk)
                yield f"event: log\ndata: {json.dumps(chunk.decode('utf-8', 'replace'))}\n\n"
                continue
            if run != last:
                last = run
                yield f"event: status\ndata: {json.dumps(run)}\n\n"
            if run is None or run["status"] not in ACTIVE:
                return
            await asyncio.sleep(0.7)

    headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    return StreamingResponse(events(), media_type="text/event-stream", headers=headers)


# ------------------------------------------------------------------------------- files, models


@router.get("/files")
def browse(project: Active, dir: str = "") -> list:
    entries = files.browse(project, dir)
    if entries is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not a readable folder")
    return entries


@router.get("/file")
def read_file(path: str, project: Active) -> FileResponse:
    return _file(files.resolve(project, path))


@router.put(
    "/uploads",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/octet-stream": {"schema": {"type": "string"}}},
        }
    },
)
async def upload(
    name: str,
    request: Request,
    project: Active,
    group: Annotated[str, Query(pattern=r"^[a-z0-9-]{0,40}$")] = "",
) -> dict:
    """The request body is the file. Returns where it went."""
    suffix = Path(name).suffix.lower()
    if suffix not in UPLOAD_TYPES:
        raise ValueError(f"Upload one of: {', '.join(sorted(UPLOAD_TYPES))}")
    stem = "".join(c if c.isalnum() or c in "-_" else "_" for c in Path(name).stem)[-60:]
    folder = project.uploads
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{time.time_ns():x}-{stem}{suffix}"
    if group:  # files that name each other (glTF with .bin, OBJ with .mtl) keep their names
        folder = folder / f"group-{group}"
        folder.mkdir(exist_ok=True)
        target = folder / f"{stem}{suffix}"
        if target.exists():  # the failure path below removes the target: never an earlier file
            raise ValueError(f"{target.name} is already in that group")
    size = 0
    try:
        with target.open("xb") as out:
            async for chunk in request.stream():
                size += len(chunk)
                if size > UPLOAD_LIMIT:
                    raise HTTPException(413, "The file is larger than 512 MB")
                out.write(chunk)
    except BaseException:
        target.unlink(missing_ok=True)
        raise
    return {"path": str(target)}


router.include_router(page_api.router)
