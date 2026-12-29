"""Models already in the project."""

from __future__ import annotations

from fastapi import APIRouter

from prometheus import audit
from prometheus.auth.deps import AdminUser, DbSession
from prometheus.studio import assets
from prometheus.studio.api.asset_checks import ModelImportIn
from prometheus.studio.api.common import Active, Runs, StudioRoute

router = APIRouter(route_class=StudioRoute)


@router.get("/project-models")
def scan_project_models(project: Active) -> list:
    """GLB files in the project folder that can become assets."""
    return assets.project_models(project)


@router.post("/project-models")
def import_model_file(
    body: ModelImportIn, project: Active, runs: Runs, me: AdminUser, db: DbSession
) -> dict:
    out = assets.import_model(runs, project, body.path, body.name.strip(), body.category)
    audit.record(db, me.user.username, "studio.asset.create", out["asset_id"])
    return out
