"""A conversation's stored messages, and the form the web UI shows them in."""

from __future__ import annotations

import json
import logging
from collections.abc import Sequence
from typing import Any, Literal

from pydantic import BaseModel
from pydantic_ai.messages import (
    ModelMessage,
    ModelMessagesTypeAdapter,
    ModelRequest,
    ModelResponse,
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

log = logging.getLogger(__name__)

RESULT_CHARS = 4000
"""Tool results shown in the UI are cut to this; the model still gets all of it."""


class ChatOption(BaseModel):
    label: str
    description: str | None = None


class ChatQuestion(BaseModel):
    header: str
    question: str
    options: list[ChatOption]
    multi_select: bool


class PlanStep(BaseModel):
    id: str
    content: str
    status: Literal["pending", "in_progress", "completed", "cancelled", "blocked"]


def plan_step(item: PlanItem) -> PlanStep:
    return PlanStep(id=item.id, content=item.content, status=item.status.value)


class ChatPart(BaseModel):
    type: Literal["text", "thinking", "tool"]
    text: str = ""
    id: str = ""
    name: str = ""
    args: str = ""
    result: str | None = None
    status: Literal["pending", "done", "denied"] | None = None
    """Tool calls only. "pending" waits for Approve or Deny, or for an answer."""
    questions: list[ChatQuestion] | None = None
    """What the assistant asks, for a call of its question tool."""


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
                p for p in message.parts
                if isinstance(p, ToolCallPart) and p.tool_call_id not in answered
            ]
    return []


def interrupted(messages: list[ModelMessage], partial_text: str) -> list[ModelMessage]:
    """`messages` from a turn that stopped part way, made valid to continue from."""
    calls = unanswered(messages)
    if calls:
        parts = [
            ToolReturnPart(c.tool_name, "Interrupted before it finished.", c.tool_call_id)
            for c in calls
        ]
        messages = [*messages, ModelRequest(parts=parts)]
    said = messages and isinstance(messages[-1], ModelResponse) and any(
        isinstance(p, TextPart) and p.content == partial_text for p in messages[-1].parts
    )
    if partial_text and not said:
        messages = [*messages, ModelResponse(parts=[TextPart(partial_text)])]
    return messages


def text_of(content: Any) -> str:
    text = content if isinstance(content, str) else json.dumps(content, default=str)
    return text if len(text) <= RESULT_CHARS else text[:RESULT_CHARS] + "…"


def ui_messages(messages: Sequence[ModelMessage]) -> list[ChatMessage]:
    out: list[ChatMessage] = []
    calls: dict[str, ChatPart] = {}

    def add(role: Literal["user", "assistant"], part: ChatPart) -> None:
        if not out or out[-1].role != role:
            out.append(ChatMessage(role=role, parts=[]))
        out[-1].parts.append(part)

    for message in messages:
        for part in message.parts:
            if isinstance(part, UserPromptPart) and isinstance(part.content, str):
                add("user", ChatPart(type="text", text=part.content))
            elif isinstance(part, TextPart) and part.content:
                add("assistant", ChatPart(type="text", text=part.content))
            elif isinstance(part, ThinkingPart) and part.content:
                add("assistant", ChatPart(type="thinking", text=part.content))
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
                call.status = "denied" if getattr(part, "outcome", None) == "denied" else "done"
    return out
