"""What the studio's routes share. Imported after `host.configure`: the request bodies take
their choices from the host."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, HTTPException, status
from fastapi.responses import FileResponse

from hephaestus_server.api.common import (
    EngineRoute,
    Runs,
    active_workspace,
    data_dir_of,
    require_person,
)
from muse_studio.host import host
from muse_studio.projects import Project

StudioRoute = EngineRoute

__all__ = [
    "FILE_HEADERS",
    "Active",
    "Category",
    "Engine",
    "Runs",
    "StudioRoute",
    "data_dir_of",
    "file_response",
    "require_person",
]

Active = Annotated[Project, Depends(active_workspace)]

Category = Literal[host().categories]

Engine = Literal[host().targets]

FILE_HEADERS = {
    "Cache-Control": "no-cache",
    # Files in the game folder are data: an SVG or HTML one must not run in the app's origin.
    "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox",
}

def file_response(path: Path | None) -> FileResponse:
    if path is None or not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    types = {".glb": "model/gltf-binary", ".md": "text/plain", ".log": "text/plain"}
    return FileResponse(path, headers=FILE_HEADERS, media_type=types.get(path.suffix.lower()))
