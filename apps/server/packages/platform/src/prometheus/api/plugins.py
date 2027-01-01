"""Installing and approving plugins (admins only), and serving their web files to
whoever is signed in. See prometheus.plugins."""

from __future__ import annotations

import mimetypes
from collections.abc import Callable
from pathlib import PurePosixPath
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Request, Response, status
from pydantic import BaseModel, Field

from prometheus import audit, plugins
from prometheus.auth.deps import AdminUser, CurrentUser, DbSession, SettingsStore

router = APIRouter(prefix="/plugins", tags=["plugins"])

PluginName = Annotated[str, Path(pattern=plugins.NAME)]


def person(user: AdminUser) -> CurrentUser:
    """Approval is a person's to give: an access token, as an agent holds, is not enough."""
    if not user.session.token_hash:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Sign in to the app to change plugins")
    return user


Person = Annotated[CurrentUser, Depends(person)]


class PluginSource(BaseModel):
    address: str = Field(min_length=1, max_length=2000)
    ref: str = Field(min_length=1, max_length=200)


class PluginApproval(BaseModel):
    hash: str = Field(pattern=r"^[0-9a-f]{64}$")


def _try[T](change: Callable[[], T]) -> T:
    try:
        return change()
    except plugins.PluginError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc


def _restart(request: Request, name: str) -> None:
    """Loads the server part at once, so that a fault in it shows now."""
    host = request.app.state.plugin_host
    host.drop(name)
    host.get(name)


@router.get("", operation_id="listPlugins")
def list_plugins(
    request: Request, _user: AdminUser, config: SettingsStore
) -> list[plugins.InstalledPlugin]:
    host = request.app.state.plugin_host
    found = plugins.installed(config.data_dir)
    return [
        p.model_copy(update={"error": host.error(p.name), "restart": host.restart_needed(p)})
        for p in found
    ]


@router.get("/web", operation_id="listPluginWeb")
def list_plugin_web(config: SettingsStore) -> list[plugins.PluginWebEntry]:
    """What the app loads, for everyone signed in."""
    return plugins.web_entries(config.data_dir)


WEB_TYPES = {".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css"}


@router.get("/{name}/files/{path:path}", include_in_schema=False)
def plugin_file(name: PluginName, path: str, config: SettingsStore) -> Response:
    content = plugins.read(config.data_dir, name, path)
    if content is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such approved file")
    suffix = PurePosixPath(path).suffix.lower()
    media = WEB_TYPES.get(suffix) or mimetypes.guess_type(path)[0]
    return Response(
        content,
        media_type=media or "application/octet-stream",
        # The address carries the plugin's hash, but a changed file must stop at once.
        headers={"Cache-Control": "no-cache"},
    )


@router.post("/inspect", operation_id="inspectPlugin")
def inspect_plugin(
    source: PluginSource, _user: Person, config: SettingsStore
) -> plugins.PluginPlan:
    """Fetches a plugin to one side, to be read before it is approved."""
    return _try(lambda: plugins.inspect(config.data_dir, source.address.strip(), source.ref))


@router.post("", operation_id="installPlugin", status_code=status.HTTP_204_NO_CONTENT)
def install_plugin(
    body: PluginApproval,
    request: Request,
    user: Person,
    db: DbSession,
    config: SettingsStore,
) -> None:
    for name in _try(lambda: plugins.install(config.data_dir, body.hash)):
        audit.record(db, user.user.username, "plugins.install", name)
        _restart(request, name)


@router.post(
    "/{name}/approve", operation_id="approvePlugin", status_code=status.HTTP_204_NO_CONTENT
)
def approve_plugin(
    name: PluginName,
    body: PluginApproval,
    request: Request,
    user: Person,
    db: DbSession,
    config: SettingsStore,
) -> None:
    _try(lambda: plugins.approve(config.data_dir, name, body.hash))
    audit.record(db, user.user.username, "plugins.approve", name)
    _restart(request, name)


@router.delete("/{name}", operation_id="removePlugin", status_code=status.HTTP_204_NO_CONTENT)
def remove_plugin(
    name: PluginName,
    request: Request,
    user: Person,
    db: DbSession,
    config: SettingsStore,
) -> None:
    _try(lambda: plugins.remove(config.data_dir, name))
    request.app.state.plugin_host.drop(name)
    audit.record(db, user.user.username, "plugins.remove", name)
