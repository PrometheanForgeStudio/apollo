"""Settings: per-user appearance, and host-wide system + AI settings (admins only)."""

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
ai_router = APIRouter(prefix="/settings", tags=["settings"])
"""Part of the assistant feature."""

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
AI_KEY = "ai"


class SystemSettings(BaseModel):
    terminal_enabled: bool = True
    """Whether the terminal is available to users."""


def _load[Model: BaseModel](db: Session, key: str, model: type[Model]) -> Model:
    """A host-wide section, or its defaults when it was never saved or is invalid."""
    row = db.get(Setting, key)
    if row is None:
        return model()
    try:
        return model.model_validate_json(row.value)
    except ValidationError:
        log.warning("ignoring invalid %s settings", key)
        return model()


def _save(db: Session, key: str, value: BaseModel) -> None:
    row = db.get(Setting, key) or Setting(key=key, value="", user_id=None)
    row.value = value.model_dump_json()
    db.add(row)
    db.commit()


@router.get("/system", operation_id="getSystemSettings")
def get_system(db: DbSession) -> SystemSettings:
    """Return host-wide system settings."""
    return _load(db, SYSTEM_KEY, SystemSettings)


@router.put(
    "/system",
    operation_id="setSystemSettings",
    dependencies=[require_admin],
)
def set_system(body: SystemSettings, me: AdminUser, db: DbSession) -> SystemSettings:
    """Save host-wide system settings (admins only)."""
    _save(db, SYSTEM_KEY, body)
    audit.record(db, me.user.username, "settings.system")
    return body


# --------------------------------------------------------------------------- AI

Program = Annotated[str, Field(min_length=1, max_length=255, pattern=r"^[^\s;&|<>()`$]+$")]
"""A program's name or path: no spaces or shell operators."""


class ModelRef(BaseModel):
    provider_id: str = Field(min_length=1, max_length=32)
    model: str = Field(min_length=1, max_length=255)


class AiSettings(BaseModel):
    default_model: ModelRef | None = None
    """Used for new chats."""
    title_model: ModelRef | None = None
    """A small model for writing chat titles."""
    advisor_model: ModelRef | None = None
    """A second model the assistant may consult once per request."""
    memory_enabled: bool = True
    """Lets the assistant keep notes across chats."""
    web_research_enabled: bool = False
    """Lets the assistant search the web."""
    spend_limit_usd: float | None = Field(default=None, gt=0, le=10_000)
    """Stops a chat once it has cost this much, for models with known prices."""
    review_model: ModelRef | None = None
    review_tool_calls: bool = False
    """Lets the review model approve clearly safe actions before the admin sees them."""
    fallback_model: ModelRef | None = None
    """Used when the chat's model fails."""
    thinking: Literal["auto", "off", "low", "medium", "high"] = "auto"
    """How long the model reasons before answering. "auto" leaves it to the model."""
    planning_enabled: bool = True
    """Lets the assistant keep a plan for longer tasks."""
    delegation_enabled: bool = True
    """Lets the assistant lead specialists and hand them work, or look-ups to a read-only run."""
    shell_enabled: bool = False
    """Lets the assistant ask to run programs (only with the "shell" feature)."""
    shell_commands: list[Program] = Field(default_factory=list, max_length=200)
    coding_enabled: bool = False
    """Lets the assistant use files in its workspace (only with the "coding" feature)."""
    sandbox_enabled: bool = False
    """Lets the assistant ask to run commands in a container (only with "sandbox")."""
    instructions: str = Field(default="", max_length=8000)
    """The admin's own, added to what every agent is told."""
    disabled_skills: list[str] = Field(default_factory=list, max_length=500)
    """Skills no agent is shown."""


def load_onboarding[Model: BaseModel](db: Session, model: type[Model]) -> Model:
    return _load(db, "onboarding", model)


def save_onboarding(db: Session, value: BaseModel) -> None:
    _save(db, "onboarding", value)


def load_ai_settings(db: Session) -> AiSettings:
    return _load(db, AI_KEY, AiSettings)


@ai_router.get("/ai", operation_id="getAiSettings")
def get_ai(db: DbSession) -> AiSettings:
    """Return host-wide AI settings."""
    return load_ai_settings(db)


@ai_router.put("/ai", operation_id="setAiSettings", dependencies=[require_admin])
def set_ai(body: AiSettings, me: AdminUser, db: DbSession) -> AiSettings:
    """Save host-wide AI settings (admins only)."""
    _save(db, AI_KEY, body)
    audit.record(db, me.user.username, "settings.ai")
    return body
