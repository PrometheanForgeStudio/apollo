"""What Apollo's own routes share, on top of the studio's."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

from fastapi import Depends, Request

from muse_studio.api.common import (
    FILE_HEADERS,
    Active,
    Category,
    Engine,
    Runs,
    StudioRoute,
    data_dir_of,
    file_response,
    require_person,
)
from muse_studio.projects import ProjectStore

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


def _projects(request: Request) -> ProjectStore:
    return ProjectStore(data_dir_of(request))


Projects = Annotated[ProjectStore, Depends(_projects)]


def absolute_folder(value: str) -> str:
    if not Path(value.strip()).expanduser().is_absolute():
        raise ValueError("Give an absolute destination folder")
    return value.strip()
