"""Workflows and custom node packs."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from hephaestus_server import workflows
from hephaestus_server.api.common import Active, EngineRoute, Runs, require_person
from prometheus import audit
from prometheus.auth.deps import AdminUser, DbSession

router = APIRouter(route_class=EngineRoute)


class WorkflowIn(BaseModel):
    workflow: dict[str, Any]
    new: bool = False  # refuse to write over a saved one
    revision: str = ""  # of the saved file being written over, as it was read


def _written(write: Callable[[], dict]) -> dict:
    try:
        return write()
    except workflows.Conflict as exc:
        raise HTTPException(409, str(exc)) from exc


class WorkflowRunIn(BaseModel):
    asset_id: str
    inputs: dict[str, str] = {}
    until: str | None = None  # run this node and what feeds it, no more
    allow_remote: bool = False


class WorkflowPlanIn(BaseModel):
    workflow: dict[str, Any]
    allow_remote: bool = False


class AssetRunIn(BaseModel):
    inputs: dict[str, str] = {}
    until: str | None = None
    allow_remote: bool = False


@router.get("/assets/{asset_id}/workflow")
def asset_workflow(asset_id: str, project: Active, version: str = "") -> dict:
    return workflows.of_asset(project, asset_id, version or None)


@router.get("/assets/{asset_id}/workflow-updated")
def asset_workflow_updated(asset_id: str, project: Active) -> dict:
    return {"updated": workflows.asset_updated(project, asset_id)}


@router.put("/assets/{asset_id}/workflow")
def save_asset_workflow(
    asset_id: str, body: WorkflowIn, project: Active, me: AdminUser, db: DbSession
) -> dict:
    saved = _written(
        lambda: workflows.save_of_asset(project, asset_id, body.workflow, body.revision)
    )
    audit.record(db, me.user.username, "studio.asset.workflow.save", asset_id)
    return saved


@router.post("/assets/{asset_id}/workflow/run")
def run_asset_workflow(
    asset_id: str, body: AssetRunIn, project: Active, runs: Runs, me: AdminUser, db: DbSession
) -> dict:
    if body.allow_remote:
        require_person(me)
    run = workflows.run_of_asset(
        runs, project, asset_id, body.inputs, body.until, body.allow_remote
    )
    action = "studio.asset.run_remote" if body.allow_remote else "studio.asset.run"
    audit.record(db, me.user.username, action, f"{asset_id} workflow")
    return run


@router.get("/workflows")
def list_workflows(project: Active) -> dict:
    return {"workflows": workflows.listing(project)}


@router.get("/workflow-types")
def workflow_types(project: Active) -> dict:
    return {"types": workflows.types(project)}


class PackApprovalIn(BaseModel):
    hash: str = Field(pattern="^[0-9a-f]{64}$")


@router.get("/node-packs")
def list_node_packs(project: Active) -> dict:
    return {"packs": workflows.node_packs(project)}


# A node pack is code that runs with the person's rights: only a person approves it.
@router.post("/node-packs/{name}/approve", openapi_extra={"x-mcp": False})
def approve_node_pack(
    name: str, body: PackApprovalIn, project: Active, me: AdminUser, db: DbSession
) -> dict:
    if not me.session.token_hash:
        raise HTTPException(403, "A person approves a node pack, in the web app")
    pack = workflows.approve_pack(project, name, body.hash)
    audit.record(db, me.user.username, "studio.nodes.approve", f"{name} {body.hash[:12]}")
    return pack


@router.post("/node-packs/{name}/revoke")
def revoke_node_pack(name: str, project: Active, me: AdminUser, db: DbSession) -> dict:
    pack = workflows.revoke_pack(project, name)
    audit.record(db, me.user.username, "studio.nodes.revoke", name)
    return pack


@router.get("/comfy-workflows")
def list_comfy_workflows(project: Active) -> dict:
    return {"workflows": workflows.comfy_workflows(project)}


# It runs in the person's ComfyUI with its custom nodes: only a person approves it.
@router.post("/comfy-workflows/{name}/approve", openapi_extra={"x-mcp": False})
def approve_comfy_workflow(
    name: str, body: PackApprovalIn, project: Active, me: AdminUser, db: DbSession
) -> dict:
    if not me.session.token_hash:
        raise HTTPException(403, "A person approves a ComfyUI workflow, in the web app")
    workflow = workflows.approve_comfy(project, name, body.hash)
    audit.record(db, me.user.username, "studio.comfy.approve", f"{name} {body.hash[:12]}")
    return workflow


@router.post("/comfy-workflows/{name}/revoke")
def revoke_comfy_workflow(name: str, project: Active, me: AdminUser, db: DbSession) -> dict:
    workflow = workflows.revoke_comfy(project, name)
    audit.record(db, me.user.username, "studio.comfy.revoke", name)
    return workflow


@router.get("/workflow-templates")
def workflow_templates(project: Active) -> dict:
    return {"templates": workflows.templates(project)}


@router.get("/workflow-templates/{template_id}")
def workflow_template(
    template_id: str,
    project: Active,
    category: str = "",
    kind: str = "",
    target: str = "",
    tier: str = "",
) -> dict:
    asset = {"category": category, "kind": kind, "target": target, "tier": tier}
    return {"workflow": workflows.template(project, template_id, asset)}


@router.post("/workflow-plan")
def plan_workflow(body: WorkflowPlanIn, project: Active) -> dict:
    """Which provider does each node, and does it fit this machine. Runs nothing."""
    return workflows.plan(project, body.workflow, body.allow_remote)


@router.post("/workflow-check")
def check_workflow(body: WorkflowIn, project: Active) -> dict:
    return {"problem": workflows.problem(project, body.workflow)}


@router.get("/workflows/{workflow_id}")
def get_workflow(workflow_id: str, project: Active) -> dict:
    return workflows.read(project, workflow_id)


@router.put("/workflows/{workflow_id}")
def save_workflow(
    workflow_id: str, body: WorkflowIn, project: Active, me: AdminUser, db: DbSession
) -> dict:
    saved = _written(
        lambda: workflows.save(project, workflow_id, body.workflow, body.new, body.revision)
    )
    audit.record(db, me.user.username, "studio.workflow.save", workflow_id)
    return saved


@router.delete("/workflows/{workflow_id}")
def delete_workflow(workflow_id: str, project: Active, me: AdminUser, db: DbSession) -> dict:
    workflows.delete(project, workflow_id)
    audit.record(db, me.user.username, "studio.workflow.delete", workflow_id)
    return {"ok": True}


@router.post("/workflows/{workflow_id}/run")
def run_workflow(
    workflow_id: str,
    body: WorkflowRunIn,
    project: Active,
    runs: Runs,
    me: AdminUser,
    db: DbSession,
) -> dict:
    if body.allow_remote:
        require_person(me)
    run = workflows.run(
        runs,
        project,
        workflow_id,
        body.asset_id,
        body.inputs,
        body.until,
        body.allow_remote,
    )
    action = "studio.workflow.run_remote" if body.allow_remote else "studio.workflow.run"
    audit.record(db, me.user.username, action, f"{body.asset_id} {workflow_id}")
    return run
