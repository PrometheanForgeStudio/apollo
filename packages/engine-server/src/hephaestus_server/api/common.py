"""What every engine route shares: errors as 400, the workspace and the run store."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Annotated

from fastapi import Depends, HTTPException, Query, Request, Response, status
from fastapi.routing import APIRoute

from hephaestus_server.host import Workspace, host
from hephaestus_server.process import PipelineError
from hephaestus_server.runs import RunStore
from prometheus.auth.deps import AdminUser

log = logging.getLogger(__name__)


class EngineRoute(APIRoute):
    """Turns what is refused into a 400 with its reason."""

    def get_route_handler(self) -> Callable[[Request], Awaitable[Response]]:
        handler = super().get_route_handler()

        async def handle(request: Request) -> Response:
            try:
                return await handler(request)
            except (PipelineError, ValueError) as exc:  # WorkspaceError, CommandError too
                log.warning("%s %s refused: %s", request.method, request.url.path, exc)
                raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc

        return handle


def data_dir_of(request: Request) -> Path:
    return request.app.state.settings.data_dir


def active_workspace(
    request: Request,
    project: Annotated[
        str | None,
        Query(description="The project's name. Without it, the one opened last."),
    ] = None,
) -> Workspace:
    store = host().workspaces(data_dir_of(request))
    return store.get(project) if project else store.active()


def _runs(request: Request) -> RunStore:
    return RunStore(data_dir_of(request))


Active = Annotated[Workspace, Depends(active_workspace)]

Runs = Annotated[RunStore, Depends(_runs)]


def require_person(me: AdminUser) -> None:
    """Sending prompts or pictures to a remote service, maybe a paid one, is a person's choice."""
    if not me.session.token_hash:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "A person opts in to remote services")
