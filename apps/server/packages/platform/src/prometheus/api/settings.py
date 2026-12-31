"""Settings: per-user appearance, and host-wide system settings (admins only)."""

from __future__ import annotations

import logging
from typing import Annotated, Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field, ValidationError
from sqlmodel import Session

from prometheus import audit
from prometheus.auth.deps import AdminUser, Authed, DbSession, require_admin
from prometheus.db.models import Setting

log = logging.getLogger(__name__)
router = APIRouter(prefix="/settings", tags=["settings"])

# Option ids come from the shadcn preset lists (generated into packages/ui themes.json).
# The server only checks their shape; the UI falls back to the default for an id it
# doesn't know, so a newer or older UI never breaks on stored settings.
OptionId = Annotated[str, Field(pattern=r"^[a-z0-9-]{1,32}$")]


class Appearance(BaseModel):
    mode: Literal["light", "dark", "system"] = "system"
    base_color: OptionId = "neutral"
    theme: OptionId = "neutral"
    """A colored theme, or the base color's own name for its matching accent."""
    chart_color: OptionId = "neutral"
    """"neutral" means the charts follow the theme."""
    font: OptionId = "inter"
    font_heading: OptionId = "inherit"
    """"inherit" means headings use the body font."""
    radius: OptionId = "default"
    language: Annotated[str, Field(pattern=r"^(auto|[a-z]{2,3}(-[A-Z]{2})?)$")] = "auto"
    """"auto" follows the browser. Otherwise a locale code the UI ships (e.g. "pt-BR"); the
    UI falls back to automatic for a code it doesn't know, like the other fields."""


@router.get("/appearance", operation_id="getAppearance")
def get_appearance(user: Authed) -> Appearance:
    """Return the signed-in user's appearance settings."""
    stored = user.user.appearance
    if not stored:
        return Appearance()
    try:
        return Appearance.model_validate_json(stored)
    except ValidationError:
        log.warning("ignoring invalid appearance settings for %s", user.user.username)
        return Appearance()


@router.put("/appearance", operation_id="setAppearance")
def set_appearance(
    body: Appearance, user: Authed, db: DbSession
) -> Appearance:
    """Save the signed-in user's appearance settings."""
    user.user.appearance = body.model_dump_json()
    db.add(user.user)
    db.commit()
    return body


# --------------------------------------------------------------------------- system

SYSTEM_KEY = "system"


class SystemSettings(BaseModel):
    terminal_enabled: bool = True
    """Whether the terminal is available to users."""


def load_setting[Model: BaseModel](db: Session, key: str, model: type[Model]) -> Model:
    """A host-wide section, or its defaults when it was never saved or is invalid."""
    row = db.get(Setting, key)
    if row is None:
        return model()
    try:
        return model.model_validate_json(row.value)
    except ValidationError:
        log.warning("ignoring invalid %s settings", key)
        return model()


def save_setting(db: Session, key: str, value: BaseModel) -> None:
    row = db.get(Setting, key) or Setting(key=key, value="", user_id=None)
    row.value = value.model_dump_json()
    db.add(row)
    db.commit()


@router.get("/system", operation_id="getSystemSettings")
def get_system(db: DbSession) -> SystemSettings:
    """Return host-wide system settings."""
    return load_setting(db, SYSTEM_KEY, SystemSettings)


@router.put(
    "/system",
    operation_id="setSystemSettings",
    dependencies=[require_admin],
)
def set_system(body: SystemSettings, me: AdminUser, db: DbSession) -> SystemSettings:
    """Save host-wide system settings (admins only)."""
    save_setting(db, SYSTEM_KEY, body)
    audit.record(db, me.user.username, "settings.system")
    return body


def load_onboarding[Model: BaseModel](db: Session, model: type[Model]) -> Model:
    return load_setting(db, "onboarding", model)


def save_onboarding(db: Session, value: BaseModel) -> None:
    save_setting(db, "onboarding", value)
