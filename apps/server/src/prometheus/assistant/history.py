"""A conversation's stored messages, and the form the web UI shows them in."""

from __future__ import annotations

import base64
import json
import logging
import re
from collections.abc import Sequence
from typing import Any, Literal

from pydantic import BaseModel, TypeAdapter
from pydantic_ai import DeferredToolRequests
from pydantic_ai.messages import (
    BinaryContent,
    ModelMessage,
    ModelMessagesTypeAdapter,
    ModelRequest,
    ModelResponse,
    NativeToolCallPart,
    NativeToolReturnPart,
    RetryPromptPart,
    TextPart,
    ThinkingPart,
    ToolCallPart,
    ToolReturnPart,
    UserPromptPart,
)
from pydantic_ai_harness.ask_user import TOOL_NAME as QUESTION_TOOL
from pydantic_ai_harness.ask_user import AskUserRequest
from pydantic_ai_harness.planning import PlanItem
from pydantic_ai_harness.sub_agents import delegated_requests

log = logging.getLogger(__name__)

RESULT_CHARS = 16_000
"""Tool results shown in the UI are cut to this; the model still gets all of it."""


class ChatOption(BaseModel):
    label: str
    description: str | None = None


class ChatQuestion(BaseModel):
    header: str
    question: str
    options: list[ChatOption]
    multi_select: bool
    custom: bool = True
    """Whether an answer of the admin's own is taken."""


class PlanStep(BaseModel):
    id: str
    content: str
    status: Literal["pending", "in_progress", "completed", "cancelled", "blocked"]


def plan_step(item: PlanItem) -> PlanStep:
    return PlanStep(id=item.id, content=item.content, status=item.status.value)


class Source(BaseModel):
    url: str
    title: str | None = None


class ChatStep(BaseModel):
    """A call a helper the assistant delegated to made."""

    name: str
    args: str = ""
    status: Literal["running", "done", "error"] = "running"


class ChatPart(BaseModel):
    type: Literal["text", "thinking", "tool", "file"]
    text: str = ""
    id: str = ""
    name: str = ""
    args: str = ""
    result: str | None = None
    status: Literal["pending", "done", "denied", "error", "streaming"] | None = None
    """Tool calls only. "pending" waits for Approve or Deny, or for an answer. "streaming"
    can be drawn already: its `args` are what of them is ready."""
    questions: list[ChatQuestion] | None = None
    """What the assistant asks, for a call of its question tool."""
    sources: list[Source] | None = None
    """Web pages a search or fetch found."""
    steps: list[ChatStep] | None = None
    """What a delegated helper did."""
    agent: str = ""
    """The specialist that asks to make this call, when it is not the assistant itself."""
    pictures: list[str] | None = None
    """Tool calls only: the pictures it returned, as data URLs."""
    url: str = ""
    """A picture the admin attached, as a data URL. A text file has `name` and `text`."""
    seconds: int | None = None
    """How long the thinking took."""


def _questions(call: ToolCallPart) -> list[ChatQuestion] | None:
    if call.tool_name != QUESTION_TOOL:
        return None
    try:
        asked = AskUserRequest.from_tool_call(call).questions
    except Exception:  # arguments the model got wrong
        return None
    return [ChatQuestion.model_validate(q.model_dump()) for q in asked]


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    parts: list[ChatPart]
    rating: Literal["good", "bad"] | None = None
    """What the admin said of a reply."""


def load(stored: str | None) -> list[ModelMessage]:
    if not stored:
        return []
    try:
        return ModelMessagesTypeAdapter.validate_json(stored)
    except ValueError:
        log.warning("a conversation's history can't be read; starting it over")
        return []


def dump(messages: Sequence[ModelMessage]) -> str:
    return ModelMessagesTypeAdapter.dump_json(list(messages)).decode()


def unanswered(messages: Sequence[ModelMessage]) -> list[ToolCallPart]:
    """Tool calls in the last reply that have no result yet."""
    for i in range(len(messages) - 1, -1, -1):
        message = messages[i]
        if isinstance(message, ModelResponse):
            answered = {
                part.tool_call_id
                for later in messages[i + 1 :]
                for part in later.parts
                if isinstance(part, ToolReturnPart | RetryPromptPart)
            }
            return [
                p
                for p in message.parts
                if isinstance(p, ToolCallPart) and p.tool_call_id not in answered
            ]
    return []


DELEGATED = "delegated"
"""Where a reply keeps the calls its helpers are waiting to have approved."""
_REQUESTS = TypeAdapter(DeferredToolRequests)


def keep_delegated(message: ModelResponse, requests: DeferredToolRequests) -> None:
    kept = _REQUESTS.dump_python(requests, mode="json")
    message.metadata = (message.metadata or {}) | {DELEGATED: kept}


def delegated(message: ModelMessage) -> DeferredToolRequests | None:
    """What the reply stopped on, when a helper is waiting."""
    kept = (message.metadata or {}).get(DELEGATED) if isinstance(message, ModelResponse) else None
    return _REQUESTS.validate_python(kept) if kept else None


def _asks(requests: DeferredToolRequests) -> dict[str, list[tuple[ToolCallPart, str]]]:
    """By delegation, each call its helper waits on, with the helper's name."""
    flat = delegated_requests(requests)
    found: dict[str, list[tuple[ToolCallPart, str]]] = {}
    for call in flat.approvals:
        if path := flat.metadata.get(call.tool_call_id, {}).get("agent_path"):
            found.setdefault(call.tool_call_id.split(":")[0], []).append((call, path[-1]))
    return found


def waiting(messages: Sequence[ModelMessage]) -> list[ToolCallPart]:
    """What the admin has to answer: a helper's calls stand in for the delegation."""
    calls = unanswered(messages)
    last = next((m for m in reversed(messages) if isinstance(m, ModelResponse)), None)
    requests = delegated(last) if last and calls else None
    if not requests:
        return calls
    asks = _asks(requests)
    return [c for call in calls for c, _ in asks.get(call.tool_call_id, [(call, "")])]


def interrupted(messages: list[ModelMessage], partial_text: str) -> list[ModelMessage]:
    """`messages` from a turn that stopped part way, made valid to continue from."""
    calls = unanswered(messages)
    if calls:
        parts = [
            ToolReturnPart(c.tool_name, "Interrupted before it finished.", c.tool_call_id)
            for c in calls
        ]
        messages = [*messages, ModelRequest(parts=parts)]
    said = (
        messages
        and isinstance(messages[-1], ModelResponse)
        and any(isinstance(p, TextPart) and p.content == partial_text for p in messages[-1].parts)
    )
    if partial_text and not said:
        messages = [*messages, ModelResponse(parts=[TextPart(partial_text)])]
    return messages


PICTURE_TYPES = ("image/png", "image/jpeg", "image/webp", "image/gif")
MOST_PICTURES = 12


def data_url(media_type: str, data: str) -> str:
    return f"data:{media_type};base64,{data}"


def pictures_of(part: ToolReturnPart | RetryPromptPart) -> list[str] | None:
    """The pictures a call returned: in its content, or kept beside it for an external agent,
    whose model has seen them already."""
    content = getattr(part, "content", None)
    found = [
        data_url(item.media_type, base64.b64encode(item.data).decode("ascii"))
        for item in (content if isinstance(content, list) else [content])
        if isinstance(item, BinaryContent) and item.media_type in PICTURE_TYPES
    ]
    meta = getattr(part, "metadata", None)
    if isinstance(meta, dict):
        found += meta.get("pictures") or []
    return found[:MOST_PICTURES] or None


def text_of(content: Any) -> str:
    # A file is not text: pictures are shown on their own.
    if isinstance(content, BinaryContent):
        content = ""
    elif isinstance(content, list) and any(isinstance(i, BinaryContent) for i in content):
        rest = [i for i in content if not isinstance(i, BinaryContent)]
        content = rest[0] if len(rest) == 1 else rest
    text = content if isinstance(content, str) else json.dumps(content, default=str)
    if len(text) <= RESULT_CHARS:
        return text
    # The end is kept too: that is where a traceback names its error.
    return f"{text[: RESULT_CHARS // 2]}\n…\n{text[-RESULT_CHARS // 2 :]}"


def sources_of(content: Any) -> list[Source]:
    """The web pages in a search or fetch result. Providers shape them differently."""
    found: dict[str, Source] = {}

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            url = value.get("url") or value.get("uri")
            if isinstance(url, str) and url.startswith(("https://", "http://")):
                title = value.get("title")
                found.setdefault(url, Source(url=url, title=title if title else None))
            value = list(value.values())
        if isinstance(value, list | tuple):
            for item in value:
                walk(item)

    walk(content)
    return list(found.values())[:20]


def failed(part: ToolReturnPart | RetryPromptPart) -> bool:
    return isinstance(part, RetryPromptPart) or part.outcome in ("failed", "retried")


ATTACHED = re.compile(r"\AAttached file (.{1,200}?):\n```\n(.*)\n```\Z", re.DOTALL)


def attached(name: str, text: str) -> str:
    """A text file as the model gets it."""
    return f"Attached file {name}:\n```\n{text}\n```"


def turns(messages: Sequence[ModelMessage]) -> list[int]:
    """Where each of the admin's messages is."""
    return [
        i
        for i, message in enumerate(messages)
        if any(isinstance(p, UserPromptPart) for p in message.parts)
    ]


def ui_messages(messages: Sequence[ModelMessage]) -> list[ChatMessage]:
    out: list[ChatMessage] = []
    calls: dict[str, ChatPart] = {}

    def add(role: Literal["user", "assistant"], part: ChatPart) -> None:
        if not out or out[-1].role != role:
            out.append(ChatMessage(role=role, parts=[]))
        out[-1].parts.append(part)

    helpers: dict[str, list[tuple[ToolCallPart, str]]] = {}
    for message in messages:
        if requests := delegated(message):
            helpers |= _asks(requests)
        times: list[int | None] = []
        if isinstance(message, ModelResponse):
            times = list((message.metadata or {}).get("thought", []))
        for part in message.parts:
            if isinstance(part, UserPromptPart):
                content = [part.content] if isinstance(part.content, str) else part.content
                # One message per prompt: a checkpoint counts them.
                out.append(ChatMessage(role="user", parts=[]))
                for at, item in enumerate(content):
                    # The first text is what was typed; a file can only follow it.
                    if isinstance(item, str) and at and (file := ATTACHED.match(item)):
                        add("user", ChatPart(type="file", name=file[1], text=file[2]))
                    elif isinstance(item, str):
                        add("user", ChatPart(type="text", text=item))
                    elif isinstance(item, BinaryContent) and item.is_image:
                        data = base64.b64encode(item.data).decode("ascii")
                        url = f"data:{item.media_type};base64,{data}"
                        add("user", ChatPart(type="file", url=url))
            elif isinstance(part, TextPart) and part.content:
                add("assistant", ChatPart(type="text", text=part.content))
            elif isinstance(part, ThinkingPart):
                seconds = times.pop(0) if times else None
                if part.content:
                    add(
                        "assistant",
                        ChatPart(type="thinking", text=part.content, seconds=seconds),
                    )
            elif isinstance(part, NativeToolCallPart):
                calls[part.tool_call_id] = ChatPart(
                    type="tool",
                    id=part.tool_call_id,
                    name=part.tool_name,
                    args=part.args_as_json_str(),
                    status="done",
                )
                add("assistant", calls[part.tool_call_id])
            elif isinstance(part, NativeToolReturnPart):
                if call := calls.get(part.tool_call_id):
                    call.result = text_of(part.content)
                    call.sources = sources_of(part.content) or None
            elif isinstance(part, ToolCallPart):
                calls[part.tool_call_id] = ChatPart(
                    type="tool",
                    id=part.tool_call_id,
                    name=part.tool_name,
                    args=part.args_as_json_str(),
                    status="pending",
                    questions=_questions(part),
                )
                add("assistant", calls[part.tool_call_id])
            elif isinstance(part, ToolReturnPart | RetryPromptPart) and (
                call := calls.get(part.tool_call_id)
            ):
                call.result = text_of(part.content)
                call.pictures = pictures_of(part)
                if getattr(part, "outcome", None) == "denied":
                    call.status = "denied"
                else:
                    call.status = "error" if failed(part) else "done"
                meta = getattr(part, "metadata", None)
                if isinstance(meta, dict) and meta.get("steps"):
                    call.steps = [ChatStep.model_validate(s) for s in meta["steps"]]
        if isinstance(message, ModelResponse) and out and out[-1].role == "assistant":
            answered = {
                p.tool_call_id
                for later in messages
                for p in later.parts
                if isinstance(p, ToolReturnPart | RetryPromptPart)
            }
            for delegation, asks in helpers.items():
                if delegation in calls and delegation not in answered:
                    # The delegation isn't what to approve: the helper's calls are.
                    calls[delegation].status = None
                    for call, agent in asks:
                        if call.tool_call_id not in calls:
                            calls[call.tool_call_id] = ChatPart(
                                type="tool",
                                id=call.tool_call_id,
                                name=call.tool_name,
                                args=call.args_as_json_str(),
                                status="pending",
                                agent=agent,
                            )
                            add("assistant", calls[call.tool_call_id])
            out[-1].rating = (message.metadata or {}).get("rating") or out[-1].rating
    return out
