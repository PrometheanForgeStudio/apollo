"""The files the app keeps in the open project's own folder."""

from pathlib import Path

from muse_studio.host import host
from muse_studio.projects import Project, ProjectError


def home(project: Project) -> Path:
    if not project.folder or not project.folder.is_dir():
        raise ProjectError("Open a folder first")
    return project.folder / host().home


def write(path: Path, text: str) -> None:
    tmp = path.with_name(f"{path.name}.tmp")
    tmp.write_text(text, "utf-8")
    tmp.replace(path)
