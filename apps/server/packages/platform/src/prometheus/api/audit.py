"""The audit log, read-only (admins only)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlmodel import col, select

from prometheus.auth.deps import AdminUser, DbSession
from prometheus.db.models import AuditEntry

router = APIRouter(prefix="/audit", tags=["audit"])


class AuditEntryOut(BaseModel):
    id: int
    at: datetime
    username: str
    action: str
    target: str | None


@router.get("", operation_id="listAuditEntries")
def list_entries(
    _user: AdminUser, db: DbSession, limit: Annotated[int, Query(ge=1, le=200)] = 100
) -> list[AuditEntryOut]:
    """The newest entries first."""
    rows = db.exec(
        select(AuditEntry)
        .order_by(col(AuditEntry.at).desc(), col(AuditEntry.id).desc())
        .limit(limit)
    ).all()
    return [
        AuditEntryOut(
            id=r.id or 0,
            # SQLite returns naive datetimes; they are stored as UTC.
            at=r.at.replace(tzinfo=r.at.tzinfo or UTC),
            username=r.username,
            action=r.action,
            target=r.target,
        )
        for r in rows
    ]
