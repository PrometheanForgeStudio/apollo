"""The files Apollo keeps in the open project's `apollo/` folder."""

from pathlib import Path

from prometheus.studio.projects import HOME, Project, ProjectError


def home(project: Project) -> Path:
    if not project.folder or not project.folder.is_dir():
        raise ProjectError("Open a folder first")
    return project.folder / HOME


def write(path: Path, text: str) -> None:
    tmp = path.with_name(f"{path.name}.tmp")
    tmp.write_text(text, "utf-8")
    tmp.replace(path)
