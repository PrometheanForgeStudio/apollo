"""Triggers (admins only) and the webhook that fires one (its secret URL is the key)."""

from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Literal

from croniter import croniter
from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlmodel import col, select

from prometheus import audit
from prometheus.auth.deps import AdminUser, DbSession
from prometheus.automation import CannotRunError, Runner
from prometheus.db.models import Trigger

router = APIRouter(prefix="/automation", tags=["automation"])
public_router = APIRouter(prefix="/automation", tags=["automation"])

WEBHOOK_GAP = timedelta(seconds=60)
"""A webhook runs at most this often, so a leaked address can't run up a bill."""


class ActionOut(BaseModel):
    id: str
    needs_prompt: bool


class TriggerIn(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    action: str = Field(max_length=64)
    prompt: str = Field(default="", max_length=10_000)
    cron: str | None = Field(default=None, max_length=64)
    """Five cron fields, in the server's local time. None makes a webhook."""


class TriggerPatch(BaseModel):
    enabled: bool


class TriggerOut(BaseModel):
    id: int
    name: str
    action: str
    prompt: str
    cron: str | None
    enabled: bool
    last_run_at: datetime | None
    last_status: Literal["running", "succeeded", "failed"] | None
    last_error: str | None


class NewTrigger(TriggerOut):
    webhook_path: str | None
    """For a webhook: where to POST. Shown this once."""


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _runner(request: Request) -> Runner:
    return request.app.state.runner


def _out(row: Trigger) -> TriggerOut:
    out = TriggerOut.model_validate(row, from_attributes=True)
    if out.last_run_at:  # SQLite hands back naive UTC
        out.last_run_at = out.last_run_at.replace(tzinfo=UTC)
    return out


def _trigger(db: DbSession, trigger_id: int) -> Trigger:
    row = db.get(Trigger, trigger_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such trigger")
    return row


@router.get("/actions", operation_id="listAutomationActions")
def list_actions(request: Request, _: AdminUser) -> list[ActionOut]:
    return [
        ActionOut(id=a.id, needs_prompt=a.needs_prompt)
        for a in request.app.state.actions.values()
    ]


@router.get("", operation_id="listTriggers")
def list_triggers(_: AdminUser, db: DbSession) -> list[TriggerOut]:
    return [_out(t) for t in db.exec(select(Trigger).order_by(col(Trigger.id))).all()]


@router.post("", operation_id="createTrigger", status_code=status.HTTP_201_CREATED)
def create_trigger(
    body: TriggerIn, request: Request, me: AdminUser, db: DbSession
) -> NewTrigger:
    action = request.app.state.actions.get(body.action)
    if action is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Unknown action")
    if action.needs_prompt and not body.prompt.strip():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "A prompt is required")
    cron = body.cron.strip() if body.cron is not None else None
    if cron is not None and (len(cron.split()) != 5 or not croniter.is_valid(cron)):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "That isn't a five-field cron expression"
        )
    token = None if cron else secrets.token_urlsafe(32)
    row = Trigger(
        user_id=me.user.id,
        name=body.name.strip(),
        action=body.action,
        prompt=body.prompt.strip(),
        cron=cron,
        token_hash=token and _hash(token),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    path = token and f"/api/automation/hooks/{token}"
    out = NewTrigger(**_out(row).model_dump(), webhook_path=path)
    audit.record(db, me.user.username, "automation.create", out.name)
    return out


@router.patch("/{trigger_id}", operation_id="updateTrigger")
def update_trigger(
    trigger_id: int, body: TriggerPatch, me: AdminUser, db: DbSession
) -> TriggerOut:
    """Turn a trigger on or off."""
    row = _trigger(db, trigger_id)
    row.enabled = body.enabled
    db.add(row)
    db.commit()
    db.refresh(row)
    out = _out(row)
    action = "automation.enable" if body.enabled else "automation.disable"
    audit.record(db, me.user.username, action, out.name)
    return out


@router.delete(
    "/{trigger_id}", operation_id="deleteTrigger", status_code=status.HTTP_204_NO_CONTENT
)
def delete_trigger(trigger_id: int, me: AdminUser, db: DbSession) -> None:
    row = _trigger(db, trigger_id)
    name = row.name
    db.delete(row)
    db.commit()
    audit.record(db, me.user.username, "automation.delete", name)


# `async`: a run is a job on the event loop.
@router.post(
    "/{trigger_id}/run", operation_id="runTrigger", status_code=status.HTTP_202_ACCEPTED
)
async def run_trigger(trigger_id: int, request: Request, me: AdminUser, db: DbSession) -> str:
    """Run now. Returns the job's id."""
    name = _trigger(db, trigger_id).name
    audit.record(db, me.user.username, "automation.run", name)
    try:
        return _runner(request).fire(trigger_id).id
    except CannotRunError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc


@public_router.post(
    "/hooks/{token}", operation_id="fireWebhook", status_code=status.HTTP_202_ACCEPTED
)
async def fire_webhook(token: str, request: Request, db: DbSession) -> None:
    """Run the trigger with this secret address. The body is ignored."""
    row = db.exec(select(Trigger).where(Trigger.token_hash == _hash(token))).first()
    if row is None or not row.enabled:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such webhook")
    if row.last_run_at and datetime.now(UTC) - row.last_run_at.replace(tzinfo=UTC) < WEBHOOK_GAP:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "It ran less than a minute ago")
    try:
        _runner(request).fire(row.id)
    except CannotRunError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
