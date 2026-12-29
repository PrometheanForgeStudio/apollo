"""What every studio route shares: errors as 400, the project and the run store."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import FileResponse
from fastapi.routing import APIRoute

from prometheus.auth.deps import AdminUser
from prometheus.studio.pipeline import PipelineError
from prometheus.studio.projects import Project, ProjectStore
from prometheus.studio.runs import RunStore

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


FILE_HEADERS = {
    "Cache-Control": "no-cache",
    # Files in the game folder are data: an SVG or HTML one must not run in the app's origin.
    "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox",
}

Category = Literal[
    "prop", "environment", "character", "sprite", "texture", "ui", "audio", "music", "vfx", "other"
]

Engine = Literal["godot", "unreal", "unity", "generic"]


def data_dir_of(request: Request) -> Path:
    return request.app.state.settings.data_dir


def _projects(request: Request) -> ProjectStore:
    return ProjectStore(data_dir_of(request))


def _runs(request: Request) -> RunStore:
    return RunStore(data_dir_of(request))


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


def file_response(path: Path | None) -> FileResponse:
    if path is None or not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    types = {".glb": "model/gltf-binary", ".md": "text/plain", ".log": "text/plain"}
    return FileResponse(path, headers=FILE_HEADERS, media_type=types.get(path.suffix.lower()))


def absolute_folder(value: str) -> str:
    if not Path(value.strip()).expanduser().is_absolute():
        raise ValueError("Give an absolute destination folder")
    return value.strip()


def require_person(me: AdminUser) -> None:
    """Sending prompts or pictures to a remote service, maybe a paid one, is a person's choice."""
    if not me.session.token_hash:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "A person opts in to remote services")
