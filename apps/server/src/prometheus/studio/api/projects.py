"""Projects: open, choose a folder, import a library."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, status
from pydantic import BaseModel, Field

from muse_server import assets_folder, library_import
from muse_server import projects as project_store
from muse_server.projects import Project
from prometheus import audit
from prometheus.auth.deps import AdminUser, DbSession
from prometheus.studio import overview
from prometheus.studio.api.common import Active, Projects, StudioRoute

router = APIRouter(route_class=StudioRoute)


def project_out(project: Project) -> dict:
    return {
        "name": project.name,
        "title": project.title,
        "folder": str(project.folder) if project.folder else None,
        "repo_root": str(project.repo_root) if project.repo_root else None,
        "exists": bool(project.repo_root is None or project.repo_root.is_dir()),
        "library": str(project.library),
        "assets_dir": assets_folder.assets_dir(project),
    }


class FolderPath(BaseModel):
    path: str = Field(min_length=1, max_length=4000)


@router.get("/projects")
def get_projects(store: Projects) -> dict:
    active, projects = store.all()
    return {"active": active, "projects": [project_out(p) for p in projects]}


@router.get("/folders")
def browse_folders(path: Annotated[str | None, Query(max_length=4000)] = None) -> dict:
    """Folders on the server, to choose a project from. No files are listed."""
    return project_store.browse(path)


@router.post("/projects/open")
def open_project(body: FolderPath, store: Projects, me: AdminUser, db: DbSession) -> dict:
    """Open a folder as a project. The first time, `<folder>/apollo/` is created."""
    project = store.open(body.path)
    overview.engine(project)  # recorded in project.json from the start
    audit.record(db, me.user.username, "studio.project.open", project.name)
    return project_out(project)


class AssetsDir(BaseModel):
    assets_dir: str = Field(min_length=1, max_length=400)


@router.put("/projects/assets-dir")
def set_assets_dir(
    body: AssetsDir, project: Active, store: Projects, me: AdminUser, db: DbSession
) -> dict:
    """Where the project's finished assets go, relative to its folder."""
    assets_folder.set_assets_dir(project, body.assets_dir)
    audit.record(db, me.user.username, "studio.project.assets-dir", body.assets_dir)
    return project_out(store.get(project.name))


@router.post("/projects/import")
def import_library(body: FolderPath, project: Active, me: AdminUser, db: DbSession) -> dict:
    """Copy the assets of another library folder into the project."""
    result = library_import.import_assets(project, body.path)
    audit.record(db, me.user.username, "studio.project.import", project.name)
    return result


@router.post("/projects/{name}/activate", status_code=status.HTTP_204_NO_CONTENT)
def activate_project(name: str, store: Projects) -> None:
    store.activate(name)


@router.delete("/projects/{name}", status_code=status.HTTP_204_NO_CONTENT)
def remove_project(name: str, store: Projects, me: AdminUser, db: DbSession) -> None:
    store.remove(name)
    audit.record(db, me.user.username, "studio.project.remove", name)
