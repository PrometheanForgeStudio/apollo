"""How the assistant is set up for this server."""

from typing import Annotated, Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlmodel import Session

from prometheus import audit
from prometheus.api.settings import load_setting, save_setting
from prometheus.auth.deps import AdminUser, DbSession, require_admin

ai_router = APIRouter(prefix="/settings", tags=["settings"])
AI_KEY = "ai"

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


def load_ai_settings(db: Session) -> AiSettings:
    return load_setting(db, AI_KEY, AiSettings)


@ai_router.get("/ai", operation_id="getAiSettings")
def get_ai(db: DbSession) -> AiSettings:
    """Return host-wide AI settings."""
    return load_ai_settings(db)


@ai_router.put("/ai", operation_id="setAiSettings", dependencies=[require_admin])
def set_ai(body: AiSettings, me: AdminUser, db: DbSession) -> AiSettings:
    """Save host-wide AI settings (admins only)."""
    save_setting(db, AI_KEY, body)
    audit.record(db, me.user.username, "settings.ai")
    return body
