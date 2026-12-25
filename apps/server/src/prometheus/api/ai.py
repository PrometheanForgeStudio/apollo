"""AI providers, integrations and each admin's list of conversations."""

from __future__ import annotations

import asyncio
import json
import secrets
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from prometheus import audit
from prometheus.ai_secrets import seal, unseal
from prometheus.assistant import external, providers
from prometheus.assistant.knowledge import delete_plan
from prometheus.auth.deps import AdminUser, DbSession
from prometheus.crypto import SecretBox
from prometheus.db.models import AiConversation, AiIntegration, AiProvider

router = APIRouter(prefix="/ai", tags=["ai"])


def _secret_box(request: Request) -> SecretBox:
    return request.app.state.secret_box


Secrets = Annotated[SecretBox, Depends(_secret_box)]


Values = dict[Annotated[str, Field(max_length=64)], Annotated[str, Field(max_length=4096)]]


class ProviderIn(BaseModel):
    kind: str = Field(max_length=32)
    name: str = Field(min_length=1, max_length=64)
    values: Values = {}


class ProviderUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    values: Values = {}
    """Secrets left empty keep their stored value."""


class ProviderOut(BaseModel):
    id: str
    kind: str
    name: str
    values: dict[str, str]
    """Non-secret settings only."""
    secrets_set: list[str]
    """Which secret fields have a stored value. The values never leave the server."""
    created_at: str


class AiConversationIn(BaseModel):
    title: str = Field(default="New chat", max_length=200)
    provider_id: str | None = Field(default=None, max_length=32)
    model: str | None = Field(default=None, max_length=255)


class AiConversationOut(BaseModel):
    id: str
    title: str
    provider_id: str | None
    model: str | None
    created_at: str
    updated_at: str


def _secret_keys(kind: str) -> set[str]:
    return {f["key"] for f in _PROVIDER_KINDS.get(kind, {}).get("fields", []) if f["secret"]}


def _config(row: AiProvider) -> dict[str, str]:
    try:
        config = json.loads(row.config or "{}")
    except ValueError:
        return {}
    if not isinstance(config, dict):
        return {}
    secret = _secret_keys(row.kind)
    return {k: str(v) for k, v in config.items() if k not in secret}


def _provider_out(row: AiProvider, box: SecretBox) -> ProviderOut:
    return ProviderOut(
        id=row.id,
        kind=row.kind,
        name=row.name,
        values=_config(row),
        secrets_set=sorted(unseal(box, row.secrets)),
        created_at=row.created_at.isoformat(),
    )


def _get_provider(db: Session, provider_id: str) -> AiProvider:
    row = db.get(AiProvider, provider_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Provider not found")
    return row


def _kinds(request: Request) -> dict[str, dict]:
    """The model providers, and the agents the app's features offer."""
    agents = {
        preset.id: {
            "label": preset.label,
            "group": "agent",
            "fields": [
                {"key": "command", "label": "Command", "required": preset.command is None,
                 "secret": False, "placeholder": preset.command,
                 "help": "Starts the agent in ACP mode on the server."},
            ],
        }
        for preset in request.app.state.agents.values()
    }
    return {**_PROVIDER_KINDS, **agents}


Kinds = Annotated[dict[str, dict], Depends(_kinds)]


def _store_provider(
    row: AiProvider, values: dict[str, str], box: SecretBox, kinds: dict[str, dict]
) -> None:
    """Check `values` against the kind's fields, then store them, secrets encrypted."""
    kind = kinds.get(row.kind)
    if kind is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Unknown provider kind")
    secret = _secret_keys(row.kind)
    values = {k: v.strip() for k, v in values.items() if v.strip()}
    unknown = values.keys() - {f["key"] for f in kind["fields"]}
    if unknown:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, f"Unknown field: {', '.join(sorted(unknown))}"
        )
    stored = unseal(box, row.secrets)
    values = {k: v for k, v in stored.items() if k in secret} | values
    for field in kind["fields"]:
        if field["required"] and field["key"] not in values:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, f"{field['label']} is required"
            )
    row.config = json.dumps({k: v for k, v in values.items() if k not in secret})
    row.secrets = seal(box, {k: v for k, v in values.items() if k in secret})


@router.get("/providers", operation_id="listAiProviders")
def list_ai_providers(_user: AdminUser, db: DbSession, box: Secrets) -> list[ProviderOut]:
    """List AI providers (admin only)."""
    rows = db.exec(select(AiProvider).order_by(AiProvider.created_at)).all()
    return [_provider_out(r, box) for r in rows]


@router.post("/providers", operation_id="createAiProvider", status_code=status.HTTP_201_CREATED)
def create_ai_provider(
    body: ProviderIn, me: AdminUser, db: DbSession, box: Secrets, kinds: Kinds
) -> ProviderOut:
    """Create an AI provider (admin only)."""
    row = AiProvider(id=secrets.token_hex(8), kind=body.kind, name=body.name.strip())
    _store_provider(row, body.values, box, kinds)
    db.add(row)
    db.commit()
    db.refresh(row)
    audit.record(db, me.user.username, "ai.provider.create", row.name)
    return _provider_out(row, box)


@router.get("/providers/{provider_id}", operation_id="getAiProvider")
def get_ai_provider(
    provider_id: str, _user: AdminUser, db: DbSession, box: Secrets
) -> ProviderOut:
    """Get an AI provider (admin only)."""
    return _provider_out(_get_provider(db, provider_id), box)


@router.put("/providers/{provider_id}", operation_id="updateAiProvider")
def update_ai_provider(
    provider_id: str,
    body: ProviderUpdate,
    me: AdminUser,
    db: DbSession,
    box: Secrets,
    kinds: Kinds,
) -> ProviderOut:
    """Change a provider's name and settings (admin only)."""
    row = _get_provider(db, provider_id)
    row.name = body.name.strip()
    _store_provider(row, body.values, box, kinds)
    db.add(row)
    db.commit()
    db.refresh(row)
    audit.record(db, me.user.username, "ai.provider.update", row.name)
    return _provider_out(row, box)


@router.delete(
    "/providers/{provider_id}",
    operation_id="deleteAiProvider",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_ai_provider(provider_id: str, me: AdminUser, db: DbSession) -> None:
    """Delete an AI provider (admin only)."""
    row = _get_provider(db, provider_id)
    name = row.name
    db.delete(row)
    db.commit()
    audit.record(db, me.user.username, "ai.provider.delete", name)


# --------------------------------------------------------------------------- Provider kinds

_PROVIDER_KINDS: dict[str, dict] = {
    "anthropic": {
        "label": "Anthropic",
        "group": "cloud",
        "fields": [
            {"key": "api_key", "label": "API key", "required": True, "secret": True,
             "placeholder": "sk-ant-…", "help": "Anthropic API key."},
            {"key": "base_url", "label": "Base URL", "required": False, "secret": False,
             "placeholder": "https://api.anthropic.com", "help": "Optional custom endpoint."},
        ],
    },
    "openai": {
        "label": "OpenAI",
        "group": "cloud",
        "fields": [
            {"key": "api_key", "label": "API key", "required": True, "secret": True,
             "placeholder": "sk-…", "help": "OpenAI API key."},
            {"key": "base_url", "label": "Base URL", "required": False, "secret": False,
             "placeholder": "https://api.openai.com/v1", "help": "Optional custom endpoint."},
        ],
    },
    "ollama": {
        "label": "Ollama",
        "group": "local",
        "fields": [
            {"key": "base_url", "label": "Base URL", "required": True, "secret": False,
             "placeholder": "http://localhost:11434", "help": "Ollama server endpoint."},
        ],
    },
    "openai-compatible": {
        "label": "OpenAI-compatible",
        "group": "custom",
        "fields": [
            {"key": "api_key", "label": "API key", "required": False, "secret": True,
             "placeholder": "sk-…", "help": "API key, if the endpoint requires one."},
            {"key": "base_url", "label": "Base URL", "required": True, "secret": False,
             "placeholder": "http://localhost:8000/v1", "help": "OpenAI-compatible endpoint."},
        ],
    },
}

class ProviderField(BaseModel):
    key: str
    label: str
    required: bool
    secret: bool
    placeholder: str | None = None
    default: str | None = None
    help: str | None = None


class ProviderKind(BaseModel):
    id: str
    label: str
    group: Literal["cloud", "local", "custom", "agent"]
    fields: list[ProviderField]


class ProviderModel(BaseModel):
    id: str
    name: str | None = None
    tools: bool | None = None


class ProviderModels(BaseModel):
    provider_id: str
    provider_name: str
    models: list[ProviderModel]
    agent: bool = False
    """An external agent, which only answers chats."""
    error: str | None = None
    """Why the models couldn't be listed. A model id can still be typed."""


class ProviderTest(BaseModel):
    models: int


@router.get("/kinds", operation_id="listAiProviderKinds")
def list_ai_provider_kinds(_user: AdminUser, kinds: Kinds) -> list[ProviderKind]:
    """List available provider kinds for the add/edit form."""
    out = []
    for kind_id, info in kinds.items():
        out.append(
            ProviderKind(
                id=kind_id,
                label=info["label"],
                group=info["group"],
                fields=[ProviderField(**f) for f in info["fields"]],
            )
        )
    return out


async def _list(
    request: Request, row: AiProvider, box: SecretBox, fresh: bool = False
) -> list[str]:
    if preset := request.app.state.agents.get(row.kind):
        command = _config(row).get("command") or preset.command
        return await external.list_models(command, request.app.state.settings.data_dir, fresh)
    return await providers.list_models(row.kind, {**_config(row), **unseal(box, row.secrets)})


@router.get("/models", operation_id="listAiProviderModels")
async def list_ai_provider_models(
    request: Request, _user: AdminUser, db: DbSession, box: Secrets
) -> list[ProviderModels]:
    """Every configured provider's models, for the model pickers."""
    rows = db.exec(select(AiProvider).order_by(AiProvider.created_at)).all()
    listed = await asyncio.gather(*(_list(request, r, box) for r in rows), return_exceptions=True)
    out = []
    for row, models in zip(rows, listed, strict=True):
        if isinstance(models, BaseException) and not isinstance(models, providers.ProviderError):
            raise models
        failed = isinstance(models, providers.ProviderError)
        out.append(
            ProviderModels(
                provider_id=row.id,
                provider_name=row.name,
                agent=row.kind in request.app.state.agents,
                models=[] if failed else [ProviderModel(id=m) for m in models],
                error=str(models) if failed else None,
            )
        )
    return out


@router.post("/providers/{provider_id}/test", operation_id="testAiProvider")
async def test_ai_provider(
    provider_id: str, request: Request, _user: AdminUser, db: DbSession, box: Secrets
) -> ProviderTest:
    """Check that the provider answers with these settings."""
    try:
        return ProviderTest(
            models=len(await _list(request, _get_provider(db, provider_id), box, fresh=True))
        )
    except providers.ProviderError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc


# --------------------------------------------------------------------------- Integrations


class IntegrationTransport(BaseModel):
    type: Literal["stdio", "http"]
    command: str | None = None
    args: list[str] | None = None
    url: str | None = None


class IntegrationIn(BaseModel):
    id: str = Field(max_length=32, pattern=r"^[a-z0-9_-]+$")
    kind: str = Field(max_length=32)
    name: str = Field(max_length=64)
    transport: IntegrationTransport
    token_env: str | None = None
    token_header: str | None = None
    token: str | None = None


class IntegrationOut(BaseModel):
    id: str
    kind: str
    name: str
    transport: IntegrationTransport
    token_env: str | None = None
    token_header: str | None = None
    secrets_set: list[str] = []


_INTEGRATION_KINDS: dict[str, dict] = {
    "mcp-filesystem": {
        "label": "Filesystem",
        "description": "Read and search local files and directories.",
    },
    "mcp-memory": {
        "label": "Memory",
        "description": "Store and retrieve notes across conversations.",
    },
    "mcp-git": {
        "label": "Git",
        "description": "Inspect local git repositories and history.",
    },
}


class IntegrationKindOut(BaseModel):
    id: str
    label: str
    description: str


@router.get("/integrations/kinds", operation_id="listAiIntegrationKinds")
def list_ai_integration_kinds(_user: AdminUser) -> list[IntegrationKindOut]:
    """List available integration kinds for the add form."""
    return [
        IntegrationKindOut(id=k, label=v["label"], description=v["description"])
        for k, v in _INTEGRATION_KINDS.items()
    ]


@router.get("/integrations", operation_id="listAiIntegrations")
def list_ai_integrations(user: AdminUser, db: DbSession, box: Secrets) -> list[IntegrationOut]:
    """List hosted integrations (admin only)."""
    rows = db.exec(select(AiIntegration).order_by(AiIntegration.id)).all()
    return [_integration_out(r, box) for r in rows]


@router.post(
    "/integrations",
    operation_id="createAiIntegration",
    status_code=status.HTTP_201_CREATED,
)
def create_ai_integration(
    body: IntegrationIn, me: AdminUser, db: DbSession, box: Secrets
) -> IntegrationOut:
    """Create a hosted integration (admin only)."""
    existing = db.exec(
        select(AiIntegration).where(AiIntegration.id == body.id)
    ).first()
    if existing is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Integration already exists")
    integration = AiIntegration(
        id=body.id,
        kind=body.kind,
        name=body.name,
        transport=body.transport.model_dump_json(),
        token_env=body.token_env,
        token_header=body.token_header,
        secrets=seal(box, {"token": body.token} if body.token else {}),
    )
    db.add(integration)
    db.commit()
    db.refresh(integration)
    audit.record(db, me.user.username, "ai.integration.create", integration.name)
    return _integration_out(integration, box)


@router.get(
    "/integrations/{integration_id}",
    operation_id="getAiIntegration",
)
def get_ai_integration(
    integration_id: str, user: AdminUser, db: DbSession, box: Secrets
) -> IntegrationOut:
    """Get a hosted integration (admin only)."""
    row = db.get(AiIntegration, integration_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Integration not found")
    return _integration_out(row, box)


@router.put(
    "/integrations/{integration_id}",
    operation_id="updateAiIntegration",
)
def update_ai_integration(
    integration_id: str,
    body: IntegrationIn,
    me: AdminUser,
    db: DbSession,
    box: Secrets,
) -> IntegrationOut:
    """Update a hosted integration (admin only)."""
    row = db.get(AiIntegration, integration_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Integration not found")
    row.kind = body.kind
    row.name = body.name
    row.transport = body.transport.model_dump_json()
    row.token_env = body.token_env
    row.token_header = body.token_header
    if body.token:
        row.secrets = seal(box, {"token": body.token})
    db.add(row)
    db.commit()
    db.refresh(row)
    audit.record(db, me.user.username, "ai.integration.update", row.name)
    return _integration_out(row, box)


@router.delete(
    "/integrations/{integration_id}",
    operation_id="deleteAiIntegration",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_ai_integration(
    integration_id: str, me: AdminUser, db: DbSession
) -> None:
    """Delete a hosted integration (admin only)."""
    row = db.get(AiIntegration, integration_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Integration not found")
    name = row.name
    db.delete(row)
    db.commit()
    audit.record(db, me.user.username, "ai.integration.delete", name)


def _integration_out(row: AiIntegration, box: SecretBox) -> IntegrationOut:
    transport = IntegrationTransport.model_validate_json(row.transport or "{}")
    return IntegrationOut(
        id=row.id,
        kind=row.kind,
        name=row.name,
        transport=transport,
        token_env=row.token_env,
        token_header=row.token_header,
        secrets_set=sorted(unseal(box, row.secrets)),
    )


@router.get("/conversations", operation_id="listAiConversations")
def list_ai_conversations(user: AdminUser, db: DbSession) -> list[AiConversationOut]:
    """List the signed-in user's AI conversations."""
    rows = db.exec(
        select(AiConversation)
        .where(AiConversation.user_id == user.user.id)
        .order_by(AiConversation.updated_at.desc())
    ).all()
    return [
        AiConversationOut(
            id=r.id,
            title=r.title,
            provider_id=r.provider_id,
            model=r.model,
            created_at=r.created_at.isoformat(),
            updated_at=r.updated_at.isoformat(),
        )
        for r in rows
    ]


@router.post(
    "/conversations",
    operation_id="createAiConversation",
    status_code=status.HTTP_201_CREATED,
)
def create_ai_conversation(
    body: AiConversationIn,
    user: AdminUser,
    db: DbSession,
) -> AiConversationOut:
    """Create an AI conversation for the signed-in user."""
    conv = AiConversation(
        id=secrets.token_urlsafe(16),
        user_id=user.user.id,
        title=body.title,
        provider_id=body.provider_id,
        model=body.model,
    )
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return AiConversationOut(
        id=conv.id,
        title=conv.title,
        provider_id=conv.provider_id,
        model=conv.model,
        created_at=conv.created_at.isoformat(),
        updated_at=conv.updated_at.isoformat(),
    )


@router.get(
    "/conversations/{conversation_id}",
    operation_id="getAiConversation",
)
def get_ai_conversation(
    conversation_id: str,
    user: AdminUser,
    db: DbSession,
) -> AiConversationOut:
    """Get one of the signed-in user's AI conversations."""
    row = db.exec(
        select(AiConversation).where(
            AiConversation.id == conversation_id,
            AiConversation.user_id == user.user.id,
        )
    ).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")
    return AiConversationOut(
        id=row.id,
        title=row.title,
        provider_id=row.provider_id,
        model=row.model,
        created_at=row.created_at.isoformat(),
        updated_at=row.updated_at.isoformat(),
    )


@router.put(
    "/conversations/{conversation_id}",
    operation_id="updateAiConversation",
)
def update_ai_conversation(
    conversation_id: str,
    body: AiConversationIn,
    user: AdminUser,
    db: DbSession,
) -> AiConversationOut:
    """Update an AI conversation (title and model) for the signed-in user."""
    row = db.exec(
        select(AiConversation).where(
            AiConversation.id == conversation_id,
            AiConversation.user_id == user.user.id,
        )
    ).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")
    row.title = body.title
    row.provider_id = body.provider_id
    row.model = body.model
    db.add(row)
    db.commit()
    db.refresh(row)
    return AiConversationOut(
        id=row.id,
        title=row.title,
        provider_id=row.provider_id,
        model=row.model,
        created_at=row.created_at.isoformat(),
        updated_at=row.updated_at.isoformat(),
    )


@router.delete(
    "/conversations/{conversation_id}",
    operation_id="deleteAiConversation",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_ai_conversation(
    conversation_id: str,
    request: Request,
    user: AdminUser,
    db: DbSession,
) -> None:
    """Delete one of the signed-in user's AI conversations."""
    row = db.exec(
        select(AiConversation).where(
            AiConversation.id == conversation_id,
            AiConversation.user_id == user.user.id,
        )
    ).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")
    db.delete(row)
    db.commit()
    await delete_plan(request.app.state.settings.data_dir, conversation_id)
