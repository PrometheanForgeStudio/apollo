"""The browser's side of `page`. Only a signed-in browser session: a token must not be able to
pose as the person's page. None of it is offered over MCP; agents use the tools."""

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from prometheus.auth.deps import AdminUser
from prometheus.studio.page import HUB, SHOT_LIMIT, STATE_LIMIT
from prometheus.studio.projects import ProjectStore

router = APIRouter(prefix="/page")
TAB = r"^[A-Za-z0-9-]{8,64}$"
Tab = Annotated[str, Query(pattern=TAB)]


def _project_name(
    request: Request, project: Annotated[str | None, Query(max_length=200)] = None
) -> str:
    store = ProjectStore(request.app.state.settings.data_dir)
    return (store.get(project) if project else store.active()).name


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


@router.get("/commands", dependencies=PERSON, openapi_extra={"x-mcp": False})
async def page_commands(request: Request, tab: Tab, name: Name) -> StreamingResponse:
    """Server-Sent Events: one `command` per thing an agent asks the page to do."""

    async def events() -> AsyncIterator[str]:
        quiet = 0.0
        # Ends by itself now and then, so a signed-out or closed tab is not served for ever.
        for _ in range(1200):
            if await request.is_disconnected():
                HUB.forget(name, tab)
                return
            for command in HUB.take(name, tab):
                quiet = 0.0
                yield f"event: command\ndata: {json.dumps(command)}\n\n"
            if quiet >= 15:
                quiet = 0.0
                yield ": open\n\n"
            quiet += 0.25
            await asyncio.sleep(0.25)

    headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    return StreamingResponse(events(), media_type="text/event-stream", headers=headers)
