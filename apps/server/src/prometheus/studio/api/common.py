"""What every studio route shares: the engine's route class and dependencies, and projects."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, HTTPException, Request, status
from fastapi.responses import FileResponse

from hephaestus_server.api.common import (
    EngineRoute,
    Runs,
    active_workspace,
    data_dir_of,
    require_person,
)
from prometheus.studio.projects import Project, ProjectStore

StudioRoute = EngineRoute

__all__ = [
    "FILE_HEADERS",
    "Active",
    "Category",
    "Engine",
    "Projects",
    "Runs",
    "StudioRoute",
    "absolute_folder",
    "data_dir_of",
    "file_response",
    "require_person",
]

FILE_HEADERS = {
    "Cache-Control": "no-cache",
    # Files in the game folder are data: an SVG or HTML one must not run in the app's origin.
    "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox",
}

Category = Literal[
    "prop", "environment", "character", "sprite", "texture", "ui", "audio", "music", "vfx", "other"
]

Engine = Literal["godot", "unreal", "unity", "generic"]


def _projects(request: Request) -> ProjectStore:
    return ProjectStore(data_dir_of(request))


Active = Annotated[Project, Depends(active_workspace)]

Projects = Annotated[ProjectStore, Depends(_projects)]


def file_response(path: Path | None) -> FileResponse:
    if path is None or not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    types = {".glb": "model/gltf-binary", ".md": "text/plain", ".log": "text/plain"}
    return FileResponse(path, headers=FILE_HEADERS, media_type=types.get(path.suffix.lower()))


def absolute_folder(value: str) -> str:
    if not Path(value.strip()).expanduser().is_absolute():
        raise ValueError("Give an absolute destination folder")
    return value.strip()
