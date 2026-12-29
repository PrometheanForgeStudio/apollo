"""What a version becomes: converted files, phone sharing, reference and note pictures."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse

from prometheus import audit
from prometheus.auth.deps import AdminUser, DbSession
from prometheus.studio import assets, phone
from prometheus.studio.api.asset_checks import ConvertIn, ReferenceIn
from prometheus.studio.api.common import Active, StudioRoute, file_response

router = APIRouter(route_class=StudioRoute)


@router.post("/assets/{asset_id}/versions/{version}/convert")
def convert_version(
    asset_id: str, version: str, body: ConvertIn, project: Active, me: AdminUser, db: DbSession
) -> dict:
    """Write a version in another format. Returns the file's name, for `output_file`."""
    coupon = body.coupon.model_dump() if body.coupon else None
    out = assets.convert(
        project,
        asset_id,
        version,
        body.format,
        body.formats,
        coupon=coupon,
        max_texture=body.max_texture,
    )
    audit.record(db, me.user.username, "studio.asset.convert", f"{asset_id} {body.format}")
    return out | {"name": Path(out["path"]).name}


# Opens a port on the local network: only a person does, never an agent.
@router.post("/assets/{asset_id}/versions/{version}/phone", openapi_extra={"x-mcp": False})
def share_with_phone(
    asset_id: str, version: str, project: Active, me: AdminUser, db: DbSession
) -> dict:
    """A link and QR code to see this version in AR on a phone on the same network."""
    if not me.session.token_hash:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "A person shares with a phone")
    out = assets.phone_link(project, asset_id, version)
    audit.record(db, me.user.username, "studio.phone.share", f"{asset_id}/{version}")
    return out


@router.delete("/phone", status_code=status.HTTP_204_NO_CONTENT, openapi_extra={"x-mcp": False})
def stop_phone_share(me: AdminUser) -> None:
    """Forget the phone link and close its port."""
    phone.SHARE.stop()


@router.get("/assets/{asset_id}/versions/{version}/output")
def output_file(asset_id: str, version: str, path: str, project: Active) -> FileResponse:
    found = assets.made_file(project, asset_id, version, "outputs", path)
    response = file_response(found)
    response.headers["Content-Disposition"] = f'attachment; filename="{found.name}"'
    return response


@router.get("/assets/{asset_id}/reference")
def get_reference(asset_id: str, project: Active) -> FileResponse:
    return file_response(assets.reference(project, asset_id))


@router.put("/assets/{asset_id}/reference")
def put_reference(asset_id: str, body: ReferenceIn, project: Active) -> dict:
    """Make an uploaded picture what the asset should look like."""
    source = Path(body.path).resolve()
    if not source.is_relative_to(project.uploads.resolve()):
        raise ValueError("Upload the picture first")
    return assets.set_reference(project, asset_id, source)


@router.get("/assets/{asset_id}/notes/{note_id}/shot")
def get_note_shot(
    asset_id: str, note_id: str, project: Active, closeup: bool = False
) -> FileResponse:
    return file_response(assets.note_shot(project, asset_id, note_id, closeup))


@router.put("/assets/{asset_id}/notes/{note_id}/shot")
def put_note_shot(
    asset_id: str, note_id: str, body: ReferenceIn, project: Active, closeup: bool = False
) -> dict:
    """Keep the uploaded screenshot of the view a note was written from."""
    source = Path(body.path).resolve()
    if not source.is_relative_to(project.uploads.resolve()) or source.suffix != ".png":
        raise ValueError("Upload the screenshot first")
    try:
        return assets.set_note_shot(project, asset_id, note_id, source, closeup)
    finally:
        source.unlink(missing_ok=True)
