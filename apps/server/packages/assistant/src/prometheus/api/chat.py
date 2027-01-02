"""Chat with the assistant. Admins only: replies spend the providers' keys, and the
tools can see and change the app."""

from __future__ import annotations

import base64
import binascii
import functools
import json
from collections.abc import Sequence
from dataclasses import replace
from typing import Literal

from fastapi import APIRouter, FastAPI, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from pydantic_ai import BinaryContent, DeferredToolResults, ToolDenied
from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart
from pydantic_ai.models import Model
from pydantic_ai_harness.ask_user import TOOL_NAME as QUESTION_TOOL
from pydantic_ai_harness.ask_user import (
    AskUserAnswer,
    AskUserRequest,
    AskUserResponse,
    ask_user_result,
)
from sqlmodel import Session

from prometheus import audit
from prometheus.ai_secrets import unseal
from prometheus.api.ai_settings import AiSettings, ModelRef, load_ai_settings
from prometheus.assistant import (
    chat,
    external,
    history,
    integrations,
    knowledge,
    providers,
    skill_jobs,
)
from prometheus.assistant.turns import Turns
from prometheus.auth.deps import AdminUser, CurrentUser, DbSession
from prometheus.crypto import SecretBox
from prometheus.db.models import AiConversation, AiProvider, User
from prometheus.mcp_server import gated_tools, offered_tools
from prometheus.tooling import Specialist, ToolContext

router = APIRouter(prefix="/ai/conversations", tags=["assistant"])

SSE = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
STREAM = {200: {"content": {"text/event-stream": {}}}}


IMAGE_TYPES = ("image/png", "image/jpeg", "image/webp", "image/gif")
IMAGE_BYTES = 5 * 1024 * 1024


class ContextUse(BaseModel):
    used: int
    """Tokens the chat takes, as of its latest reply."""
    limit: int


class ChatOut(BaseModel):
    title: str
    model: ModelRef | None
    """The chat's own model, or the default for new chats."""
    messages: list[history.ChatMessage]
    running: bool
    """A reply is being written; read again shortly."""
    plan: list[history.PlanStep]
    errors: list[str]
    """What went wrong in the latest reply."""
    asking: list[history.ChatPart]
    """Tool calls an external agent is waiting for permission to make, while it replies."""
    context: ContextUse | None
    """None when the model doesn't say how much it takes."""
    cost: float
    """US dollars, for models with known prices."""


class Picture(BaseModel):
    media_type: str
    data: str = Field(max_length=IMAGE_BYTES * 4 // 3 + 4)
    """Base64."""


TEXT_CHARS = 100_000


class TextFile(BaseModel):
    name: str = Field(min_length=1, max_length=200, pattern=r"^[^\r\n:]+$")
    text: str = Field(max_length=TEXT_CHARS)


class FeedbackIn(BaseModel):
    turn: int = Field(ge=0)
    """Which of the admin's messages the reply answers, from 0."""
    rating: Literal["good", "bad"] | None


class RestoreIn(BaseModel):
    keep: int = Field(ge=0)
    """How many of the admin's messages, with their replies, stay."""


class MessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=100_000)
    model: ModelRef | None = None
    """Switch the chat to this model."""
    thinking: Literal["auto", "off", "low", "medium", "high"] | None = None
    """How hard to think about this one; None is the setting."""
    pictures: list[Picture] = Field(default_factory=list, max_length=4)
    files: list[TextFile] = Field(default_factory=list, max_length=16)
    """Attached files, and what the app says about what the message is about."""


class QuestionAnswer(BaseModel):
    header: str = Field(min_length=1, max_length=100)
    selected: list[str] = Field(default_factory=list, max_length=100)
    """The labels picked; ignored when `custom` is given."""
    custom: str | None = Field(default=None, max_length=1000)
    """The admin's own answer instead of an option."""


class PermissionIn(BaseModel):
    call_id: str = Field(min_length=1, max_length=64)
    approved: bool = False
    answers: list[QuestionAnswer] | None = Field(default=None, max_length=20)
    """For a question: the answers, or null to skip it."""


class ApprovalsIn(BaseModel):
    decisions: dict[str, bool] = Field(default_factory=dict)
    """Every tool call waiting for approval, approved or not."""
    answers: dict[str, list[QuestionAnswer] | None] = Field(default_factory=dict)
    """Every waiting question call's answers, or null to skip it."""


def _answer(call: ToolCallPart, answers: list[QuestionAnswer] | None) -> object:
    try:
        request = AskUserRequest.from_tool_call(call)
        if answers is None:
            return ask_user_result(request, AskUserResponse(cancelled=True))
        given = tuple(
            AskUserAnswer(header=a.header, custom_answer=a.custom.strip())
            if a.custom and a.custom.strip()
            else AskUserAnswer(header=a.header, selected=tuple(a.selected))
            for a in answers
        )
        return ask_user_result(request, AskUserResponse(answers=given))
    except ValueError as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Those answers don't fit the questions"
        ) from exc


def _pictures(given: list[Picture]) -> list[BinaryContent]:
    found = []
    for picture in given:
        try:
            data = base64.b64decode(picture.data, validate=True)
        except binascii.Error:
            data = b""
        if picture.media_type not in IMAGE_TYPES or not 0 < len(data) <= IMAGE_BYTES:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                "Attach PNG, JPEG, WebP or GIF pictures of up to 5 MB",
            )
        found.append(BinaryContent(data, media_type=picture.media_type))
    return found


async def _context(
    request: Request, db: Session, ref: ModelRef | None, messages: list[ModelMessage]
) -> ContextUse | None:
    last = next((m for m in reversed(messages) if isinstance(m, ModelResponse)), None)
    if last is None:
        return None
    if told := (last.provider_details or {}).get("context"):  # an external agent says
        return ContextUse(**told) if told.get("limit") else None
    used = last.usage.input_tokens + last.usage.output_tokens
    if not used or ref is None or db.get(AiProvider, ref.provider_id) is None:
        return None
    if build_agent(request.app, db, ref):
        return None
    try:
        _, model = build_model(db, request.app.state.secret_box, ref)
    except HTTPException:
        return None
    window = await providers.served_context(model) or model.context_window
    return ContextUse(used=used, limit=window) if window else None


def _agent_plan(messages: list[ModelMessage]) -> list[history.PlanStep]:
    """An external agent's steps, if it wrote the latest reply."""
    last = next((m for m in reversed(messages) if isinstance(m, ModelResponse)), None)
    found = (last.provider_details or {}).get("plan", []) if last else []
    return [history.PlanStep.model_validate(step) for step in found]


def _turns(request: Request) -> Turns:
    return request.app.state.turns


def _conversation(db: Session, conversation_id: str, me: CurrentUser) -> AiConversation:
    row = db.get(AiConversation, conversation_id)
    if row is None or row.user_id != me.user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")
    return row


def _model_ref(row: AiConversation, settings: AiSettings) -> ModelRef | None:
    if row.provider_id and row.model:
        return ModelRef(provider_id=row.provider_id, model=row.model)
    return settings.default_model


def build_model(db: Session, box: SecretBox, ref: ModelRef) -> tuple[str, Model]:
    provider = db.get(AiProvider, ref.provider_id)
    if provider is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "That model's provider is gone; pick another"
        )
    values = {**json.loads(provider.config or "{}"), **unseal(box, provider.secrets)}
    try:
        return provider.kind, providers.build_model(provider.kind, values, ref.model)
    except providers.ProviderError as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "That provider can't be used here; pick another"
        ) from exc


def build_agent(app: FastAPI, db: Session, ref: ModelRef) -> external.Agent | None:
    """The external agent `ref` points at, or None if it points at a model."""
    provider = db.get(AiProvider, ref.provider_id)
    preset = app.state.agents.get(provider.kind) if provider else None
    if preset is None:
        return None
    command = json.loads(provider.config or "{}").get("command") or preset.command
    return external.Agent(provider.id, provider.name, command, ref.model)


def _mcp_url(request: Request) -> str | None:
    """This server's MCP endpoint, at the address it listens on."""
    server = request.scope.get("server")
    loaded = any(path == "/api/mcp" for f in request.app.state.features for path, _ in f.endpoints)
    if not loaded or not server or server[1] is None:
        return None
    host = f"[{server[0]}]" if ":" in server[0] else server[0]
    return f"http://{host}:{server[1]}/api/mcp"


def _specialists(request: Request) -> list[Specialist]:
    return [
        specialist
        for feature in request.app.state.features
        if feature.specialists
        for specialist in feature.specialists(request.app.state.settings.data_dir)
    ]


def _unlisted_skills(request: Request, disabled: list[str]) -> list[str]:
    """The skills not to list: the switched off, and those another was chosen over."""
    data_dir = request.app.state.settings.data_dir
    roots = [f.skills() for f in request.app.state.features if f.skills]
    on = [name for name in knowledge.skill_folders(data_dir, roots) if name not in disabled]
    return [*disabled, *skill_jobs.unlisted(data_dir, on)]


def _request(request: Request, db: Session, me: CurrentUser, row: AiConversation) -> chat.Request:
    """Everything a reply needs. Fails here, before the stream, if no model is set."""
    if _turns(request).running(row.id):
        raise HTTPException(status.HTTP_409_CONFLICT, "A reply is still being written")
    box: SecretBox = request.app.state.secret_box
    settings = load_ai_settings(db)
    ref = _model_ref(row, settings)
    if ref is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Pick a model first")
    limit = settings.spend_limit_usd
    if limit and row.cost_usd >= limit:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"This chat reached the spend limit of ${limit:g}. Start a new one.",
        )
    local = [
        server
        for feature in request.app.state.features
        if feature.local_mcp
        for server in feature.local_mcp(request.app.state.settings.data_dir)
    ]
    briefing = "\n\n".join(
        said
        for feature in request.app.state.features
        if feature.briefing
        and (said := feature.briefing(request.app.state.settings.data_dir, row.id))
    )
    agent = build_agent(request.app, db, ref)
    if agent:
        kind, model = "", None
        agent = replace(
            agent,
            mcp_url=_mcp_url(request),
            mcp_tools=frozenset(offered_tools(request.app.state.tools)),
            asks=request.app.state.asks,
            local_mcp=tuple(local),
            gated_tools=frozenset(gated_tools(request.app.state.tools)),
            # One named like the app's own server would clash with its tool names.
            instructions="\n\n".join(
                filter(
                    None,
                    [
                        *chat.guides(request.app.state.tools),
                        chat.own_instructions(settings.instructions),
                        briefing,
                    ],
                )
            ),
            integrations=tuple(
                row
                for row in integrations.installed(db, request.app.state.settings.data_dir)
                if row.id not in {server.name for server in local}
            ),
            box=box,
        )
    else:
        kind, model = build_model(db, box, ref)

    def optional(other: ModelRef | None) -> Model | None:
        if other is None or db.get(AiProvider, other.provider_id) is None:
            return None
        if build_agent(request.app, db, other):  # an agent can't do a model's side jobs
            return None
        return build_model(db, box, other)[1]

    return chat.Request(
        conversation_id=row.id,
        context=ToolContext(
            request.app.state.db.engine,
            me.user.id,
            me.user.username,
            request.app.state.settings.data_dir,
        ),
        model=model,
        agent=agent,
        title_model=optional(settings.title_model),
        advisor_model=optional(settings.advisor_model),
        tools=request.app.state.tools,
        integrations=integrations.installed(db, request.app.state.settings.data_dir),
        local_mcp=local,
        box=box,
        memory=settings.memory_enabled,
        web_search=settings.web_research_enabled and kind in providers.WEB_SEARCH_KINDS,
        messages=history.load(row.history),
        transcript=history.load(row.transcript or row.history),
        fallback_model=optional(settings.fallback_model),
        thinking=settings.thinking,
        web_fetch=settings.web_research_enabled and kind == "anthropic",
        planning=settings.planning_enabled,
        delegation=settings.delegation_enabled,
        specialists=_specialists(request) if settings.delegation_enabled else [],
        briefing=briefing,
        ask_user=True,
        review_model=optional(settings.review_model) if settings.review_tool_calls else None,
        spent=row.cost_usd,
        spend_limit=limit,
        instructions=settings.instructions,
        disabled_skills=_unlisted_skills(request, settings.disabled_skills),
    )


def _start(request: Request, me: CurrentUser, turn: chat.Request, said: dict) -> None:
    _turns(request).start(
        turn.conversation_id,
        me.user.id,
        functools.partial(chat.run_turn, turn),
        said,
        history.ui_messages(turn.transcript),
    )


def start_reply(
    app: FastAPI,
    server: tuple[str, int | None],
    user: User,
    conversation_id: str,
    text: str,
    attachments: Sequence[str | BinaryContent] = (),
) -> None:
    """Start a reply for `user` with nobody at a browser, as sending `text` would. `server` is
    where this server listens, for agents that call back. Call on the event loop."""
    scope = {"type": "http", "app": app, "server": server, "headers": []}
    request, me = Request(scope), CurrentUser(user, None)
    with Session(app.state.db.engine) as db:
        turn = _request(request, db, me, _conversation(db, conversation_id, me))
    turn.prompt = text
    turn.attachments = list(attachments)
    _start(request, me, turn, {"text": text, "pictures": [], "files": []})


@router.get("/{conversation_id}/chat", operation_id="getChat")
async def get_chat(conversation_id: str, request: Request, me: AdminUser, db: DbSession) -> ChatOut:
    row = _conversation(db, conversation_id, me)
    ref = _model_ref(row, load_ai_settings(db))
    turn = _turns(request).get(row.id)
    running = _turns(request).running(row.id)
    return ChatOut(
        title=row.title,
        model=ref,
        context=await _context(request, db, ref, history.load(row.history)),
        cost=row.cost_usd,
        # While a reply is written, its events add to the chat as it was when it started.
        messages=turn.messages
        if turn and running
        else history.ui_messages(history.load(row.transcript or row.history)),
        running=running,
        errors=turn.errors if turn and not running else [],
        asking=request.app.state.asks.waiting(row.id),
        plan=_agent_plan(history.load(row.history))
        or [
            history.plan_step(item)
            for item in await knowledge.plan_of(request.app.state.settings.data_dir, row.id)
        ],
    )


# `async`: the reply lives on the event loop.
@router.get(
    "/{conversation_id}/events",
    operation_id="followChatReply",
    response_class=StreamingResponse,
    responses=STREAM,
    openapi_extra={"x-mcp": False},
)
async def follow_reply(
    conversation_id: str, request: Request, me: AdminUser, db: DbSession
) -> StreamingResponse:
    """Server-Sent Events of the reply being written, or the one that ended last, from its
    start or after `Last-Event-ID`: `start` (the message it answers), `text` and `thinking`
    (more of the reply), `thought` (how long the last thinking took), `tool`, `tool_output`
    (what a running call has printed so far), `tool_result`, `steps` (what a delegated helper
    does), `plan`, `permission` and `permission_done` (an external agent asks to use a tool),
    `error` and `done`."""
    row = _conversation(db, conversation_id, me)
    events = _turns(request).follow(row.id, request.headers.get("last-event-id", ""))
    # Not held open for as long as the reply takes.
    db.close()
    return StreamingResponse(events, media_type="text/event-stream", headers=SSE)


# `async`: a reply is a task on the event loop, and checking that none is running and
# starting one must happen without another request in between.
@router.post(
    "/{conversation_id}/messages",
    operation_id="sendChatMessage",
    status_code=status.HTTP_202_ACCEPTED,
)
async def send_message(
    conversation_id: str, body: MessageIn, request: Request, me: AdminUser, db: DbSession
) -> None:
    """Start a reply. Follow it with `followChatReply`."""
    row = _conversation(db, conversation_id, me)
    if body.model:
        row.provider_id, row.model = body.model.provider_id, body.model.model
        db.add(row)
        db.commit()
    pictures = _pictures(body.pictures)
    turn = _request(request, db, me, row)
    turn.prompt = body.text
    turn.attachments = [*(history.attached(f.name, f.text) for f in body.files), *pictures]
    if body.thinking:
        turn.thinking = body.thinking
    if waiting := history.unanswered(turn.messages):
        denied = ToolDenied("Not approved: the admin sent a new message instead.")
        unanswered = "The admin didn't answer; they sent a new message instead."
        turn.approvals = DeferredToolResults(
            approvals={c.tool_call_id: denied for c in waiting if c.tool_name != QUESTION_TOOL},
            calls={c.tool_call_id: unanswered for c in waiting if c.tool_name == QUESTION_TOOL},
        )
    _start(request, me, turn, body.model_dump(include={"text", "pictures", "files"}))


@router.post(
    "/{conversation_id}/approvals",
    operation_id="decideChatApprovals",
    status_code=status.HTTP_202_ACCEPTED,
)
async def decide_approvals(
    conversation_id: str, body: ApprovalsIn, request: Request, me: AdminUser, db: DbSession
) -> None:
    """Approve or deny the waiting tool calls and answer questions; the reply then goes on."""
    row = _conversation(db, conversation_id, me)
    turn = _request(request, db, me, row)
    waiting = {c.tool_call_id: c for c in history.waiting(turn.messages)}
    questions = {i for i, c in waiting.items() if c.tool_name == QUESTION_TOOL}
    if (
        not waiting
        or body.decisions.keys() != waiting.keys() - questions
        or body.answers.keys() != questions
    ):
        raise HTTPException(status.HTTP_409_CONFLICT, "Those approvals are no longer waiting")
    answers = {i: _answer(waiting[i], given) for i, given in body.answers.items()}
    for call_id, approved in body.decisions.items():
        action = "assistant.approve" if approved else "assistant.deny"
        audit.record(db, me.user.username, action, waiting[call_id].tool_name)
    turn.approvals = DeferredToolResults(
        approvals={
            call_id: True if approved else ToolDenied("The admin denied this.")
            for call_id, approved in body.decisions.items()
        },
        calls=answers,
    )
    _start(request, me, turn, {"text": None, "pictures": [], "files": []})


# `async`: a reply that finishes would write over the rating.
@router.post(
    "/{conversation_id}/feedback",
    operation_id="rateChatReply",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def rate_reply(
    conversation_id: str, body: FeedbackIn, request: Request, me: AdminUser, db: DbSession
) -> None:
    """Say whether a reply was good. It is kept with the chat and sent nowhere."""
    row = _conversation(db, conversation_id, me)
    if _turns(request).running(row.id):
        raise HTTPException(status.HTTP_409_CONFLICT, "Wait for the reply, or stop it")
    messages = history.load(row.transcript or row.history)
    starts = [*history.turns(messages), len(messages)]
    reply = None
    if body.turn < len(starts) - 1:
        within = messages[starts[body.turn] : starts[body.turn + 1]]
        reply = next((m for m in reversed(within) if isinstance(m, ModelResponse)), None)
    if reply is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "There is no such reply")
    reply.metadata = (reply.metadata or {}) | {"rating": body.rating}
    row.transcript = history.dump(messages)
    db.add(row)
    db.commit()


# `async`: no reply may start between the check and the write.
@router.post(
    "/{conversation_id}/restore",
    operation_id="restoreChat",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def restore_chat(
    conversation_id: str, body: RestoreIn, request: Request, me: AdminUser, db: DbSession
) -> None:
    """Drop every message after a checkpoint. What tools already changed stays changed."""
    row = _conversation(db, conversation_id, me)
    if _turns(request).running(row.id):
        raise HTTPException(status.HTTP_409_CONFLICT, "Wait for the reply, or stop it")
    messages = history.load(row.transcript or row.history)
    starts = history.turns(messages)
    if body.keep >= len(starts):
        raise HTTPException(status.HTTP_409_CONFLICT, "There is nothing after that")
    kept = messages[: starts[body.keep]]
    for message in kept:
        # An agent's own session still holds what is dropped here: start a new one.
        if isinstance(message, ModelResponse) and message.provider_details:
            details = dict(message.provider_details)
            details.pop("session", None)
            message.provider_details = details
    kept = history.interrupted(kept, "")
    row.history = row.transcript = history.dump(kept)
    db.add(row)
    db.commit()
    audit.record(db, me.user.username, "assistant.restore", row.id)


# `async`: the waiting reply lives on the event loop.
@router.post(
    "/{conversation_id}/permissions",
    operation_id="answerChatPermission",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def answer_permission(
    conversation_id: str, body: PermissionIn, request: Request, me: AdminUser, db: DbSession
) -> None:
    """Allow or refuse a tool call, or answer a question, an external agent is waiting on."""
    row = _conversation(db, conversation_id, me)
    if request.app.state.asks.answer(row.id, body.call_id, body) is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Those approvals are no longer waiting")


@router.post(
    "/{conversation_id}/stop", operation_id="stopChat", status_code=status.HTTP_202_ACCEPTED
)
async def stop_chat(conversation_id: str, request: Request, me: AdminUser, db: DbSession) -> None:
    """Stop the reply being written, keeping what it has so far."""
    row = _conversation(db, conversation_id, me)
    if not _turns(request).stop(row.id):
        raise HTTPException(status.HTTP_409_CONFLICT, "No reply is being written")
