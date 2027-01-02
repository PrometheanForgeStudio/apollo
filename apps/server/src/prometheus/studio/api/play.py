"""Running the game, and the shots and notes taken while it runs."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from muse_server import task_list
from prometheus import audit
from prometheus.auth.deps import AdminUser, DbSession
from prometheus.studio import builds, play
from prometheus.studio.api.common import Active, StudioRoute, data_dir_of, file_response

router = APIRouter(route_class=StudioRoute)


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
    return play.status(data_dir_of(request), project)


@router.post("/play")
def run_game(
    body: RunGame, request: Request, project: Active, me: AdminUser, db: DbSession
) -> dict:
    """`confirm` is set in the answer when a person has to agree to run the branch first."""
    # A call with an MCP token has no browser session, so it can't agree for the person.
    person = bool(me.session.token_hash)
    ask = play.start(
        data_dir_of(request), project, body.kind, body.build, body.confirm, person, body.preset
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
    play.set_unattended(data_dir_of(request), project.name, body.on)
    audit.record(
        db, me.user.username, f"studio.play.unattended.{'on' if body.on else 'off'}", project.name
    )


@router.post("/play/stop", status_code=status.HTTP_204_NO_CONTENT)
def stop_game(request: Request) -> None:
    play.stop(data_dir_of(request))


@router.post("/play/shots")
def take_shot(request: Request, project: Active) -> dict:
    return play.screenshot(data_dir_of(request), project)


@router.get("/play/shots/{name}", response_class=FileResponse)
def get_shot(name: str, project: Active) -> FileResponse:
    return file_response(play.shot(project, name))


@router.post("/play/notes", status_code=status.HTTP_201_CREATED)
def add_shot_note(body: ShotNote, request: Request, project: Active, me: AdminUser) -> dict:
    """A note on a picture. On a branch it goes to the branch's task, otherwise it is a new one."""
    path = play.shot(project, body.shot)
    if not path or not path.is_file():
        raise ValueError("That picture is gone")
    text = body.text.strip()
    note = {"shot": body.shot, "x": body.x, "y": body.y, "text": text}
    build = builds.get(data_dir_of(request), project, body.build) if body.build else None
    if build:
        task = task_list.add_note(project, build["task_id"], note)
    else:
        task = task_list.add_task(project, text[:200], note)
    chat = build["conversations"].get(str(me.user.id)) if build else None
    return {"task": task, "conversation_id": chat, "path": str(path)}
