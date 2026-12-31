"""The project's files and uploads."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request, status
from fastapi.responses import FileResponse

from prometheus.studio import assets, files
from prometheus.studio.api.common import Active, StudioRoute, file_response

router = APIRouter(route_class=StudioRoute)


UPLOAD_TYPES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".wav", ".ogg", *assets.MODEL_FILES}
UPLOAD_TYPES |= {".pdf", ".md", ".txt"}  # documents a workflow reads
UPLOAD_TYPES |= {".bvh", ".mp4", ".mov", ".webm", ".exr"}  # motion and linear-light pictures

UPLOAD_TYPES |= {".bin", ".mtl"}  # what a glTF or OBJ names beside it

UPLOAD_LIMIT = 512 * 1024 * 1024


@router.get("/files")
def browse(project: Active, dir: str = "") -> list:
    entries = files.browse(project, dir)
    if entries is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not a readable folder")
    return entries


@router.get("/file")
def read_file(path: str, project: Active) -> FileResponse:
    return file_response(files.resolve(project, path))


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
