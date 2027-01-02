"""Copies, finishes, export, publishing, Roblox and disclosure."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from hephaestus_server.process import run_json
from muse_server import assets
from muse_server.api.asset_checks import CopyIn, FinishesIn
from muse_server.api.assets import VersionIn
from prometheus import audit
from prometheus.auth.deps import AdminUser, DbSession
from prometheus.studio.api.common import Active, Runs, StudioRoute, absolute_folder

router = APIRouter(route_class=StudioRoute)


class FolderIn(BaseModel):
    to: str = Field(max_length=4000)
    version: str | None = None


class RobloxIn(FolderIn):
    kind: Literal["prop", "character", "accessory"] | None = None
    height_studs: float | None = Field(default=None, ge=0.05, le=2048)


class DisclosureIn(FolderIn):
    format: Literal["both", "json", "md"] = "both"


@router.post("/assets/{asset_id}/duplicate")
def duplicate_asset(
    asset_id: str, body: CopyIn, project: Active, runs: Runs, me: AdminUser, db: DbSession
) -> dict:
    """A new asset that starts as a copy of one version."""
    out = assets.duplicate(runs, project, asset_id, body.version, body.name.strip())
    audit.record(db, me.user.username, "studio.asset.create", out["asset_id"])
    return out


@router.post("/assets/{asset_id}/finishes")
def finish_variants(asset_id: str, body: FinishesIn, project: Active, runs: Runs) -> dict:
    """A new version with colour finishes the viewer and games can switch between."""
    return assets.finishes(runs, project, asset_id, body.version, body.finishes)


@router.post("/assets/{asset_id}/export")
def export_asset(
    asset_id: str, body: FolderIn, project: Active, me: AdminUser, db: DbSession
) -> dict:
    """Copy a package into a chosen folder. The pipeline never overwrites."""
    args = [assets.check(assets.ASSET_ID, asset_id, "asset id"), f"--to={absolute_folder(body.to)}"]
    if body.version:
        args.append(f"--version={assets.check(assets.VERSION, body.version, 'version')}")
    out = run_json(project, "asset", "export", *args)
    audit.record(db, me.user.username, "studio.asset.export", f"{asset_id} to {body.to}"[:500])
    return out


@router.post("/assets/{asset_id}/publish")
def publish_asset(
    asset_id: str, body: VersionIn | None, project: Active, me: AdminUser, db: DbSession
) -> dict:
    """Add a version's package to the game folder, replacing only what Apollo wrote."""
    args = [assets.check(assets.ASSET_ID, asset_id, "asset id")]
    if body:
        args.append(f"--version={assets.check(assets.VERSION, body.version, 'version')}")
    out = run_json(project, "asset", "publish", *args)
    audit.record(db, me.user.username, "studio.asset.publish", asset_id)
    return out


@router.post("/assets/{asset_id}/roblox")
def export_roblox(
    asset_id: str, body: RobloxIn, project: Active, me: AdminUser, db: DbSession
) -> dict:
    """Write a Roblox-ready copy of a package into a chosen folder, with its checks."""
    args = [assets.check(assets.ASSET_ID, asset_id, "asset id"), f"--to={absolute_folder(body.to)}"]
    if body.version:
        args.append(f"--version={assets.check(assets.VERSION, body.version, 'version')}")
    if body.kind:
        args.append(f"--kind={body.kind}")
    if body.height_studs is not None:
        args.append(f"--height-studs={body.height_studs}")
    out = run_json(project, "asset", "roblox", *args, timeout=900)
    audit.record(db, me.user.username, "studio.asset.roblox", f"{asset_id} to {body.to}"[:500])
    return out


@router.post("/assets/{asset_id}/disclosure")
def disclosure(asset_id: str, body: DisclosureIn, project: Active) -> dict:
    """Write the Steam AI-content disclosure report into a chosen folder."""
    args = [
        assets.check(assets.ASSET_ID, asset_id, "asset id"),
        f"--to={absolute_folder(body.to)}",
        f"--format={body.format}",
    ]
    if body.version:
        args.append(f"--version={assets.check(assets.VERSION, body.version, 'version')}")
    return run_json(project, "asset", "disclosure", *args)


@router.get("/reviews")
def reviews(project: Active) -> dict:
    """Every approval gate waiting for a decision."""
    return run_json(project, "asset", "approvals", "--all")
