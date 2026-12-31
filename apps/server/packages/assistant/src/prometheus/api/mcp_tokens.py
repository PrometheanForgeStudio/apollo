"""Access tokens for the MCP endpoint. Admins only."""

import secrets
from datetime import datetime

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from sqlmodel import col, select

from prometheus import audit
from prometheus.auth.deps import AdminUser, DbSession
from prometheus.db.models import ApiToken
from prometheus.mcp_server import hash_token

router = APIRouter(prefix="/mcp/tokens", tags=["mcp"])


class TokenIn(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    full_control: bool = False


class TokenOut(BaseModel):
    id: int
    name: str
    full_control: bool
    created_at: datetime
    last_used_at: datetime | None


class NewToken(TokenOut):
    token: str
    """Shown this once; only its hash is kept."""


@router.get("", operation_id="listMcpTokens")
def list_tokens(me: AdminUser, db: DbSession) -> list[TokenOut]:
    """Your own tokens."""
    query = select(ApiToken).where(ApiToken.user_id == me.user.id).order_by(col(ApiToken.id))
    return [TokenOut.model_validate(t, from_attributes=True) for t in db.exec(query).all()]


@router.post("", operation_id="createMcpToken", status_code=status.HTTP_201_CREATED)
def create_token(body: TokenIn, me: AdminUser, db: DbSession) -> NewToken:
    token = secrets.token_urlsafe(32)
    row = ApiToken(
        user_id=me.user.id,
        name=body.name.strip(),
        token_hash=hash_token(token),
        full_control=body.full_control,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    out = NewToken(**TokenOut.model_validate(row, from_attributes=True).model_dump(), token=token)
    action = "mcp.token.create_full" if out.full_control else "mcp.token.create"
    audit.record(db, me.user.username, action, out.name)
    return out


@router.delete(
    "/{token_id}", operation_id="deleteMcpToken", status_code=status.HTTP_204_NO_CONTENT
)
def delete_token(token_id: int, me: AdminUser, db: DbSession) -> None:
    row = db.get(ApiToken, token_id)
    if row is None or row.user_id != me.user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such token")
    name = row.name
    db.delete(row)
    db.commit()
    audit.record(db, me.user.username, "mcp.token.delete", name)
