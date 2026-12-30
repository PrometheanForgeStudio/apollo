"""The asset library: assets, versions, runs on them and their gates."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Response, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from prometheus import audit
from prometheus.auth.deps import AdminUser, DbSession
from prometheus.studio import agent_nodes, assets, preview
from prometheus.studio.api.common import (
    Active,
    Category,
    Engine,
    Runs,
    StudioRoute,
    file_response,
    require_person,
)
from prometheus.studio.pipeline import run_json
from prometheus.studio.runs import ACTIVE

router = APIRouter(route_class=StudioRoute)


class AssetIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    category: Category = "prop"
    engine: Engine = "godot"
    brief: str = Field(default="", max_length=4000)


class RunIn(BaseModel):
    pipeline: str = "prop-3d"
    params: dict[str, Any] = {}
    from_version: str | None = None
    from_stage: str | None = None  # keep from_version's stages before this one
    until: str | None = None  # a workflow: run this node and what feeds it, no more
    node: str | None = None  # the same, and make this node's outputs again
    allow_remote: bool = False


class VersionIn(BaseModel):
    version: str


class DecisionIn(BaseModel):
    version: str
    stage: str
    approve: bool
    note: str = Field(default="", max_length=2000)


class FolderIn(BaseModel):
    to: str = Field(max_length=4000)
    version: str | None = None


class RobloxIn(FolderIn):
    kind: Literal["prop", "character", "accessory"] | None = None
    height_studs: float | None = Field(default=None, ge=0.05, le=2048)


class DisclosureIn(FolderIn):
    format: Literal["both", "json", "md"] = "both"


@router.get("/assets")
def list_assets(project: Active) -> dict:
    return assets.list_assets(project)


@router.post("/assets", status_code=status.HTTP_201_CREATED)
def create_asset(body: AssetIn, project: Active, me: AdminUser, db: DbSession) -> dict:
    record = assets.create(project, body.name.strip(), body.category, body.engine, body.brief)
    audit.record(db, me.user.username, "studio.asset.create", record["id"])
    return record


@router.get("/preview/latest")
def preview_latest(project: Active) -> dict:
    return preview.latest(project)


@router.get("/preview/files")
def preview_files(asset: str, version: str, project: Active) -> dict:
    assets.check(assets.ASSET_ID, asset, "asset id")
    assets.check(assets.VERSION, version, "version")
    return preview.files(project, asset, version)


@router.get("/preview/blender", response_class=Response)
def preview_blender(project: Active) -> Response:
    """The newest build script's picture as a PNG. 404 when none ran lately."""
    image = preview.build_picture(project)
    if image is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No build picture yet")
    return Response(image, media_type="image/png", headers={"Cache-Control": "no-store"})


@router.get("/assets/{asset_id}")
def show_asset(asset_id: str, project: Active) -> dict:
    return assets.show(project, asset_id)


@router.get("/assets/{asset_id}/versions/{version}")
def show_version(asset_id: str, version: str, project: Active, runs: Runs) -> dict:
    record = assets.show(project, asset_id, version)
    for stage, asked in agent_nodes.waiting(runs, asset_id, version).items():
        if stage in record.get("stages", {}):
            record["stages"][stage]["waiting"] = asked
    return record


@router.get("/assets/{asset_id}/versions/{version}/workflow")
def version_workflow(asset_id: str, version: str, project: Active) -> dict:
    return {"workflow": assets.version_workflow(project, asset_id, version)}


@router.get("/assets/{asset_id}/versions/{version}/file")
def asset_file(asset_id: str, version: str, path: str, project: Active) -> FileResponse:
    return file_response(assets.version_file(project, asset_id, version, path))


@router.delete("/assets/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_asset(asset_id: str, project: Active, me: AdminUser, db: DbSession, runs: Runs) -> None:
    assets.check(assets.ASSET_ID, asset_id, "asset id")
    busy = [r for r in runs.all() if r["status"] in ACTIVE and asset_id in r["args"]]
    if busy:
        raise HTTPException(status.HTTP_409_CONFLICT, "Stop this asset's runs first")
    run_json(project, "asset", "delete", asset_id, "--yes")
    audit.record(db, me.user.username, "studio.asset.delete", asset_id)


@router.post("/assets/{asset_id}/run")
def run_asset(
    asset_id: str, body: RunIn, project: Active, runs: Runs, me: AdminUser, db: DbSession
) -> dict:
    if body.allow_remote:
        require_person(me)
    run = assets.start_run(
        runs,
        project,
        asset_id,
        body.pipeline,
        body.params,
        body.from_version,
        body.allow_remote,
        from_stage=body.from_stage,
        until=body.until,
        node=body.node,
    )
    action = "studio.asset.run_remote" if body.allow_remote else "studio.asset.run"
    audit.record(db, me.user.username, action, f"{asset_id} {body.pipeline}")
    return run


@router.post("/assets/{asset_id}/resume")
def resume_asset(asset_id: str, body: VersionIn, project: Active, runs: Runs) -> dict:
    return assets.resume(runs, project, asset_id, body.version)


class StageIn(BaseModel):
    stage: str


@router.post("/assets/{asset_id}/forget")
def forget_stage(
    asset_id: str, body: StageIn, project: Active, me: AdminUser, db: DbSession
) -> dict:
    """The next run makes this workflow node again instead of reusing it."""
    assets.forget(project, asset_id, body.stage)
    audit.record(db, me.user.username, "studio.asset.forget", f"{asset_id} {body.stage}")
    return {"ok": True}


@router.post("/assets/{asset_id}/decide")
def decide_gate(
    asset_id: str, body: DecisionIn, project: Active, runs: Runs, me: AdminUser, db: DbSession
) -> dict:
    """Record the decision. Approving the last waiting gate carries the run on (`run`)."""
    # A call with an MCP token has no browser session. It may reject a script, never approve one.
    if body.approve and assets.person_only(body.stage) and not me.session.token_hash:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "A person approves a change script or a download, in the web app",
        )
    out = assets.decide(project, asset_id, body.version, body.stage, body.approve, body.note)
    action = "studio.gate.approve" if body.approve else "studio.gate.reject"
    audit.record(db, me.user.username, action, f"{asset_id}/{body.version}/{body.stage}")
    if body.approve:
        out["run"] = assets.continue_after_gates(runs, project, asset_id, body.version)
    return out
