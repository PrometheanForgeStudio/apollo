"""Notes pinned on an asset."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, status
from pydantic import BaseModel, Field

from prometheus.auth.deps import AdminUser
from prometheus.studio import assets
from prometheus.studio.api.common import Active, StudioRoute

router = APIRouter(route_class=StudioRoute)


class NoteIn(BaseModel):
    version: str
    text: str = Field(min_length=1, max_length=4000)
    point: list[float] | None = Field(default=None, min_length=3, max_length=3)
    detail: dict[str, Any] | None = None
    """What the pin hit and where it was seen from: normal, object, material, camera."""


class ReplyIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class NoteStatusIn(BaseModel):
    status: str


@router.get("/assets/{asset_id}/notes")
def get_notes(asset_id: str, project: Active) -> list:
    """The change requests pinned on an asset, with whether each was acted on."""
    return assets.notes(project, asset_id)


@router.post("/assets/{asset_id}/notes", status_code=status.HTTP_201_CREATED)
def add_note(asset_id: str, body: NoteIn, project: Active, me: AdminUser) -> dict:
    return assets.add_note(
        project,
        asset_id,
        body.version,
        body.text,
        body.point,
        me.user.username,
        body.detail,
    )


@router.post("/assets/{asset_id}/notes/{note_id}/reply")
def reply_note(asset_id: str, note_id: str, body: ReplyIn, project: Active, me: AdminUser) -> dict:
    return assets.reply_note(project, asset_id, note_id, body.text, me.user.username)


@router.put("/assets/{asset_id}/notes/{note_id}")
def set_note(
    asset_id: str, note_id: str, body: NoteStatusIn, project: Active, me: AdminUser
) -> dict:
    return assets.set_note(project, asset_id, note_id, body.status)
