"""What an asset is for: details, defaults, variations, batches and reviews."""

from __future__ import annotations

from fastapi import APIRouter, status
from fastapi.responses import FileResponse

from prometheus import audit
from prometheus.auth.deps import AdminUser, DbSession
from prometheus.studio import assets
from prometheus.studio.api.asset_checks import BatchIn, DefaultsIn, DetailsIn, VariationsIn
from prometheus.studio.api.common import Active, Runs, StudioRoute, file_response

router = APIRouter(route_class=StudioRoute)


@router.put("/assets/{asset_id}/details")
def put_asset_details(asset_id: str, body: DetailsIn, project: Active) -> dict:
    """Name, category, tags, brief, and what it is for. Only what is sent changes."""
    return assets.set_details(project, asset_id, body.model_dump(exclude_unset=True))


@router.get("/asset-defaults")
def get_asset_defaults(project: Active) -> dict:
    return assets.defaults(project)


@router.put("/asset-defaults")
def put_asset_defaults(body: DefaultsIn, project: Active) -> dict:
    return assets.defaults(project, body.model_dump(exclude_unset=True))


@router.post("/assets/{asset_id}/variations")
def add_variations(
    asset_id: str,
    body: VariationsIn,
    project: Active,
    runs: Runs,
    me: AdminUser,
    db: DbSession,
) -> list:
    """New assets copied from a version, each with what to change pinned as a note."""
    wanted = [v.model_dump() for v in body.variations]
    out = assets.make_variations(runs, project, asset_id, body.version, wanted, body.copy_notes)
    audit.record(db, me.user.username, "studio.asset.variations", f"{asset_id} {len(out)}")
    return out


@router.get("/batches")
def list_batches(project: Active) -> list:
    return assets.batches(project)


@router.post("/batches", status_code=status.HTTP_201_CREATED)
def add_batch(body: BatchIn, project: Active, me: AdminUser, db: DbSession) -> dict:
    """Create the assets of a list, with a shared look. Nothing is built yet."""
    out = assets.new_batch(project, body.model_dump(exclude_none=True))
    audit.record(db, me.user.username, "studio.batch.create", out["id"])
    return out


@router.get("/batches/{batch_id}")
def read_batch(batch_id: str, project: Active) -> dict:
    return assets.batch(project, batch_id)


@router.get("/assets/{asset_id}/versions/{version}/review")
def review_file(asset_id: str, version: str, path: str, project: Active) -> FileResponse:
    return file_response(assets.made_file(project, asset_id, version, "reviews", path))
