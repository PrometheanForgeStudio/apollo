"""Pipelines, providers, add-ons and components."""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from prometheus import audit
from prometheus.auth.deps import AdminUser, DbSession
from prometheus.studio import assets
from prometheus.studio.api.common import Active, Runs, StudioRoute
from prometheus.studio.pipeline import run_json

router = APIRouter(route_class=StudioRoute)


@router.get("/pipelines")
def pipelines(project: Active) -> list:
    return run_json(project, "pipeline", "list")


class PlanIn(BaseModel):
    pipeline: str
    params: dict[str, Any] = {}


@router.post("/plan")
def plan(body: PlanIn, project: Active) -> dict:
    """Which provider does each stage, and does it fit this machine. Runs nothing."""
    past = assets.past_minutes(project, body.pipeline)
    return assets.plan(project, body.pipeline, body.params) | {"past_minutes": past}


_providers: dict[str, tuple[float, dict]] = {}


@router.get("/providers")
def providers(project: Active, refresh: bool = False) -> dict:
    cached = _providers.get(project.name)
    if refresh or cached is None or time.monotonic() - cached[0] > 30:
        cached = (time.monotonic(), run_json(project, "provider", "list"))
        _providers[project.name] = cached
    return cached[1]


@router.post("/providers/{provider_id}/install")
def install_provider(
    provider_id: str, project: Active, runs: Runs, me: AdminUser, db: DbSession
) -> dict:
    assets.check(assets.PIPELINE, provider_id, "provider id")
    run = runs.start(project, ["provider", "install", provider_id], ["provider", "install"])
    _providers.clear()
    audit.record(db, me.user.username, "studio.provider.install", provider_id)
    return run


@router.get("/addons")
def addons(project: Active) -> list:
    """Installed add-ons and their tools. Run one with the prop-3d pipeline, source "addon"."""
    return run_json(project, "addon", "list")


class AddOnIn(BaseModel):
    source: str = Field(min_length=1, max_length=500)
    confirm: bool = False


# An add-on runs other people's code: a person reads the plan and installs it, never an agent.
@router.post("/addons", openapi_extra={"x-mcp": False})
def add_addon(body: AddOnIn, project: Active, me: AdminUser, db: DbSession) -> dict:
    """The install plan; with confirm, install it."""
    if body.source.startswith("-"):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "That is not a repository address"
        )
    # cloning, and an add-on's own setup, take longer than an ordinary question
    done = run_json(
        project,
        "addon",
        "add",
        body.source,
        *(["--yes"] if body.confirm else []),
        timeout=1900 if body.confirm else 600,
    )
    if body.confirm:
        _providers.clear()
        audit.record(db, me.user.username, "studio.addon.add", body.source[:200])
    return done


@router.post("/addons/{addon_id}/remove")
def remove_addon(addon_id: str, project: Active, me: AdminUser, db: DbSession) -> dict:
    assets.check(assets.PIPELINE, addon_id, "add-on id")
    done = run_json(project, "addon", "remove", addon_id)
    _providers.clear()
    audit.record(db, me.user.username, "studio.addon.remove", addon_id)
    return done


@router.get("/blender-helpers")
def blender_helpers(project: Active) -> dict:
    """The Blender helper scripts: what each does, its mode and how to run it."""
    return run_json(project, "blender-helpers")


@router.get("/components")
def components(project: Active) -> list:
    return run_json(project, "component", "list")


@router.post("/components/{component_id}/install")
def install_component(
    component_id: str, project: Active, runs: Runs, me: AdminUser, db: DbSession
) -> dict:
    assets.check(assets.PIPELINE, component_id, "component id")
    # The studio's dialog showed the size, source and licence: that is the consent --yes records.
    args = ["component", "install", component_id, "--yes"]
    run = runs.start(project, args, ["component", "install"])
    _providers.clear()
    audit.record(db, me.user.username, "studio.component.install", component_id)
    return run


class AgreeIn(BaseModel):
    country: str = Field(min_length=2, max_length=2, pattern="^[A-Za-z]{2}$")


# A licence warning is approved by a person in the web app, never by an agent on their behalf.
@router.post("/components/{component_id}/accept", openapi_extra={"x-mcp": False})
def accept_component(
    component_id: str, body: AgreeIn, project: Active, me: AdminUser, db: DbSession
) -> dict:
    """Record that this user agreed to a model's licence from the country they declare."""
    assets.check(assets.PIPELINE, component_id, "component id")
    done = run_json(
        project, "component", "accept", component_id, f"--country={body.country}", "--yes"
    )
    _providers.clear()
    where = f"{component_id} from {body.country.upper()}"
    audit.record(db, me.user.username, "studio.component.accept", where)
    return done["component"]


@router.post("/components/{component_id}/revoke")
def revoke_component(component_id: str, project: Active, me: AdminUser, db: DbSession) -> dict:
    assets.check(assets.PIPELINE, component_id, "component id")
    done = run_json(project, "component", "revoke", component_id)
    _providers.clear()
    audit.record(db, me.user.username, "studio.component.revoke", component_id)
    return done["component"]


@router.post("/components/{component_id}/remove")
def remove_component(component_id: str, project: Active, me: AdminUser, db: DbSession) -> dict:
    assets.check(assets.PIPELINE, component_id, "component id")
    done = run_json(project, "component", "remove", component_id, "--yes")
    _providers.clear()
    audit.record(db, me.user.username, "studio.component.remove", component_id)
    return done["component"]
