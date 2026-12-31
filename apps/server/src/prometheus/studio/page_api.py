"""The browser's side of `page`. Only a signed-in browser session: a token must not be able to
pose as the person's page. None of it is offered over MCP; agents use the tools."""

import asyncio
import contextlib
import json
from collections.abc import AsyncIterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlmodel import Session

from hephaestus_server.runs import RunStore
from prometheus.auth.deps import AdminUser
from prometheus.db.models import AiConversation
from prometheus.studio import changes
from prometheus.studio.page import HUB, SHOT_LIMIT, STATE_LIMIT
from prometheus.studio.projects import Project, ProjectStore

router = APIRouter(prefix="/page")
TAB = r"^[A-Za-z0-9-]{8,64}$"
Tab = Annotated[str, Query(pattern=TAB)]


def _project(
    request: Request, project: Annotated[str | None, Query(max_length=200)] = None
) -> Project:
    store = ProjectStore(request.app.state.settings.data_dir)
    return store.get(project) if project else store.active()


Opened = Annotated[Project, Depends(_project)]


def _project_name(project: Opened) -> str:
    return project.name


def _person(me: AdminUser) -> None:
    if not me.session.token_hash:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the web page does this")


Name = Annotated[str, Depends(_project_name)]
PERSON = [Depends(_person)]


class PageState(BaseModel):
    state: dict[str, Any]
    used: bool = False


class PageResult(BaseModel):
    result: dict[str, Any]


@router.post("/state", status_code=204, dependencies=PERSON, openapi_extra={"x-mcp": False})
def put_page_state(body: PageState, tab: Tab, name: Name) -> None:
    """What the tab shows now."""
    if len(json.dumps(body.state)) > STATE_LIMIT:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Too much page state")
    HUB.report(name, tab, body.state, body.used)


@router.post(
    "/results/{number}",
    status_code=204,
    dependencies=PERSON,
    openapi_extra={"x-mcp": False},
)
def put_page_result(
    number: Annotated[int, Path(ge=1)], body: PageResult, tab: Tab, name: Name
) -> None:
    """The answer to one command."""
    if len(json.dumps(body.result)) > SHOT_LIMIT + STATE_LIMIT:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Too large")
    if not HUB.answer(name, tab, number, body.result):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Nothing is waiting for that")


def _title(request: Request, conversation_id: str) -> str | None:
    with Session(request.app.state.db.engine) as db:
        row = db.get(AiConversation, conversation_id)
        return row.title if row else None


@router.get("/commands", dependencies=PERSON, openapi_extra={"x-mcp": False})
async def page_commands(
    request: Request,
    tab: Tab,
    name: Name,
    project: Opened,
    me: AdminUser,
    replies_after: Annotated[int | None, Query(ge=0)] = None,
) -> StreamingResponse:
    """Server-Sent Events, the page's one stream: `command` per thing an agent asks the page to
    do, `ready` once files are watched, then `change` with the topics that have something new.
    `reply` says one of the person's chat replies ended or waits for them, after `replies_after`
    or the last id seen; `cursor` says where that count stands."""
    runs = RunStore(request.app.state.settings.data_dir).root

    turns = request.app.state.turns
    user_id = me.user.id
    seen = request.headers.get("last-event-id", "")
    after = int(seen) if seen.isdigit() else replies_after
    if after is None:
        after = turns.count
    elif after > turns.count:  # counted by a server that has since restarted
        after = 0

    async def events() -> AsyncIterator[str]:
        nonlocal after
        yield f"id: {after}\nevent: cursor\ndata: {after}\n\n"
        changed: set[str] = set()
        watching = asyncio.Event()
        stop = asyncio.Event()

        async def follow() -> None:
            async for found in changes.watch(runs, project.library, stop):
                watching.set()
                changed.update(found)

        follower = asyncio.create_task(follow())
        quiet = 0.0
        ready = False
        try:
            # Ends by itself now and then, so a signed-out or closed tab is not served for ever.
            for _ in range(1200):
                if await request.is_disconnected():
                    HUB.forget(name, tab)
                    return
                for command in HUB.take(name, tab):
                    quiet = 0.0
                    yield f"event: command\ndata: {json.dumps(command)}\n\n"
                for news in [n for n in turns.news if n.number > after]:
                    after = news.number
                    title = _title(request, news.conversation_id)
                    if news.user_id == user_id and title is not None:
                        quiet = 0.0
                        said = {
                            "number": news.number,
                            "conversation": news.conversation_id,
                            "title": title,
                            "kind": news.kind,
                        }
                        yield f"id: {after}\nevent: reply\ndata: {json.dumps(said)}\n\n"
                if not ready and watching.is_set():
                    ready = True
                    yield "event: ready\ndata: {}\n\n"
                if changed:
                    quiet = 0.0
                    topics = sorted(changed)
                    changed.clear()
                    yield f"event: change\ndata: {json.dumps(topics)}\n\n"
                # Without a watcher, end the stream: the page goes back to asking on a timer.
                if follower.done():
                    follower.result()
                    return
                if quiet >= 15:
                    quiet = 0.0
                    yield ": open\n\n"
                quiet += 0.25
                await asyncio.sleep(0.25)
        finally:
            stop.set()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await follower

    headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    return StreamingResponse(events(), media_type="text/event-stream", headers=headers)
