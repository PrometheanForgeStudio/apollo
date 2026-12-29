"""The conversations kept with the project."""

from __future__ import annotations

from fastapi import APIRouter, Request, status
from pydantic import BaseModel, Field

from prometheus.auth.deps import AdminUser, DbSession
from prometheus.studio import conversations
from prometheus.studio.api.common import Active, StudioRoute, data_dir_of

router = APIRouter(route_class=StudioRoute)


class ConversationIn(BaseModel):
    conversation_id: str = Field(min_length=1, max_length=32)


@router.get("/assets/{asset_id}/conversation")
def get_conversation(
    asset_id: str, request: Request, project: Active, me: AdminUser, db: DbSession
) -> dict:
    """The signed-in user's chat about an asset, and what asset chats have cost so far."""
    data = data_dir_of(request)
    return {
        "conversation_id": conversations.get(db, data, me.user.id, project.name, asset_id),
        "estimate": conversations.estimate(db, data),
    }


@router.put("/assets/{asset_id}/conversation", status_code=status.HTTP_204_NO_CONTENT)
def set_conversation(
    asset_id: str,
    body: ConversationIn,
    request: Request,
    project: Active,
    me: AdminUser,
    db: DbSession,
) -> None:
    conversations.keep(
        db, data_dir_of(request), me.user.id, project.name, asset_id, body.conversation_id
    )
