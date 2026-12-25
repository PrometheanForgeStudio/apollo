"""The template's database tables; an app's own go in app_models.py. Every change here needs an
Alembic migration in db/migrations/versions; tests/test_db.py fails if they drift apart."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import DateTime
from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(UTC)


class User(SQLModel, table=True):
    """An account. First account created is an admin."""

    __tablename__ = "users"

    id: int | None = Field(default=None, primary_key=True)
    username: str = Field(unique=True, index=True, max_length=64)
    password_hash: str
    is_admin: bool = True
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    theme: str | None = None
    """UI theme id (light/dark/system or a named theme)."""
    language: str | None = None
    """UI language tag (e.g. "en", "de-DE")."""
    appearance: str | None = None
    """Per-user appearance settings as JSON (mode, base color, theme, fonts, …)."""


class AuthSession(SQLModel, table=True):
    """A signed-in browser. Only a SHA-256 of the cookie token is stored."""

    __tablename__ = "sessions"

    id: int | None = Field(default=None, primary_key=True)
    token_hash: str = Field(unique=True, index=True, max_length=64)
    user_id: int = Field(foreign_key="users.id", index=True, ondelete="CASCADE")
    csrf_token: str = Field(max_length=64)
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    expires_at: datetime = Field(sa_type=DateTime(timezone=True))


class Setting(SQLModel, table=True):
    """Account-scoped or host-wide preferences, keyed per key (+ user)."""

    __tablename__ = "settings"

    key: str = Field(primary_key=True, max_length=64)
    value: str
    user_id: int | None = Field(foreign_key="users.id", index=True, ondelete="CASCADE")


class AiProvider(SQLModel, table=True):
    """An AI provider the assistant can use (server-wide)."""

    __tablename__ = "ai_providers"

    id: str = Field(primary_key=True, max_length=32)
    kind: str = Field(max_length=32)
    """Provider id, e.g. "anthropic", "openai", "ollama"."""
    name: str = Field(max_length=64)
    config: str = "{}"
    """Non-secret settings as JSON, e.g. {"base_url": "…"}."""
    secrets: str | None = None
    """Secret settings (API keys) as JSON, encrypted with prometheus.crypto.SecretBox."""
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))


class AiConversation(SQLModel, table=True):
    """An assistant chat. `history` is the conversation as JSON."""

    __tablename__ = "ai_conversations"

    id: str = Field(primary_key=True, max_length=32)
    user_id: int = Field(foreign_key="users.id", index=True, ondelete="CASCADE")
    title: str = Field(default="New chat", max_length=200)
    provider_id: str | None = Field(default=None, max_length=32)
    model: str | None = Field(default=None, max_length=255)
    history: str | None = None
    """What the model gets; long chats are compacted."""
    transcript: str | None = None
    """The whole chat, for the admin. None for chats from before compaction."""
    cost_usd: float = Field(default=0, sa_column_kwargs={"server_default": "0"})
    """What the model calls of this chat cost, for models with known prices."""
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_type=DateTime(timezone=True),
        index=True,
    )


class AiIntegration(SQLModel, table=True):
    """A hosted tool integration the assistant can call (server-wide)."""

    __tablename__ = "ai_integrations"

    id: str = Field(primary_key=True, max_length=32)
    kind: str = Field(max_length=32)
    """Integration kind id, e.g. "mcp-filesystem"."""
    name: str = Field(max_length=64)
    transport: str = Field(default="{}")
    """JSON transport config: {"type": "stdio"|"http", "command": "…", "url": "…"}."""
    token_env: str | None = None
    """Env var name the integration reads its token from (stdio)."""
    token_header: str | None = None
    """HTTP header name the integration sends its token in (http)."""
    secrets: str | None = None
    """Secret token (API key) as JSON, encrypted with prometheus.crypto.SecretBox."""
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))


class AuditEntry(SQLModel, table=True):
    """Who did what. Never edited, only appended (see prometheus.audit)."""

    __tablename__ = "audit_log"

    id: int | None = Field(default=None, primary_key=True)
    at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True), index=True)
    username: str = Field(max_length=64)
    """Kept as text, so entries outlive the account."""
    action: str = Field(max_length=64)
    target: str | None = Field(default=None, max_length=255)


class AiNote(SQLModel, table=True):
    """Something the assistant remembers across one admin's chats."""

    __tablename__ = "ai_notes"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True, ondelete="CASCADE")
    text: str = Field(max_length=500)
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))


class ApiToken(SQLModel, table=True):
    """An access token for the MCP endpoint. Only a SHA-256 of it is stored."""

    __tablename__ = "api_tokens"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True, ondelete="CASCADE")
    name: str = Field(max_length=64)
    token_hash: str = Field(unique=True, index=True, max_length=64)
    full_control: bool = False
    """Offers the whole REST API, not only the tools that read."""
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    last_used_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))


class Trigger(SQLModel, table=True):
    """A schedule or webhook that runs an action (see prometheus.automation)."""

    __tablename__ = "triggers"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True, ondelete="CASCADE")
    name: str = Field(max_length=64)
    action: str = Field(max_length=64)
    prompt: str = Field(default="", max_length=10000)
    cron: str | None = Field(default=None, max_length=64)
    """None for a webhook."""
    token_hash: str | None = Field(default=None, unique=True, index=True, max_length=64)
    """SHA-256 of a webhook's secret."""
    enabled: bool = True
    created_at: datetime = Field(default_factory=utcnow, sa_type=DateTime(timezone=True))
    last_run_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    last_status: str | None = Field(default=None, max_length=16)
    last_error: str | None = Field(default=None, max_length=500)
