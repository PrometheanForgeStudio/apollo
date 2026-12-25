"""Pydantic AI Harness capabilities every run gets: staying on track, untrusted tool
results, and long chats. No settings, keys or services.

The order matters: repair a call's arguments first, screen tool results before the rest see
them, and keep the transcript recorder ahead of compaction.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import KW_ONLY, dataclass, field
from datetime import timedelta
from pathlib import Path
from typing import Any

from pydantic_ai import RunContext, ToolDefinition
from pydantic_ai.capabilities import (
    AbstractCapability,
    Caching,
    CompactionThreshold,
    RetryOnModelErrors,
)
from pydantic_ai.exceptions import ToolFailed
from pydantic_ai.messages import (
    ModelMessage,
    RetryPromptPart,
    ToolCallPart,
    ToolReturn,
    ToolReturnPart,
    UserPromptPart,
)
from pydantic_ai.models import Model, ModelRequestContext
from pydantic_ai_harness import (
    AnnounceCurrentTime,
    ClampOversizedMessages,
    ClearToolResults,
    DetectLoops,
    GuardrailResult,
    PromptInjectionDefender,
    RepairToolArguments,
    ReportToolErrors,
    SummarizingCompaction,
    TieredCompaction,
    ToolGuardrail,
    ToolOutputLimits,
    WarnNearLimits,
    WrapUpAtLimits,
)
from pydantic_ai_harness.guardrails import ToolResultInfo
from pydantic_ai_harness.guardrails.detectors import for_tool_result_text, redact_secrets
from pydantic_ai_harness.tool_output_limits import Band, LocalFileOverflowStore, Spill, Truncate
from sqlmodel import Session

from prometheus import audit

SPILL_OVER = 60_000
"""Characters. Above what any of the app's own tools returns on purpose."""
SPILL_KEPT = timedelta(days=7)

COMPACT_AT = 0.75
"""Of the model's context window; the rest is room for the reply."""
COMPACT_TO = 0.5
KEEP_RECENT = 0.2
UNKNOWN_WINDOW = 32_000
"""Tokens, for a model whose window isn't known (a local or compatible server)."""
MAX_PART_CHARS = 200_000
KEPT_MESSAGES = 20
KEPT_MESSAGE_CHARS = 1_000
"""Of each of the admin's summarized messages: a small model's summary can miss what they
said, and what they said is what they expect it to remember."""
MIN_WINDOW = 8_000
"""Below this, compacting wouldn't help: the instructions and tools alone nearly fill it."""

PLACEHOLDER = "[redacted:"


# --------------------------------------------------------------------- untrusted results

_redact_tool_return = for_tool_result_text(redact_secrets, on_other="allow")


def _redact(value: Any) -> Any:
    """`value` with secrets redacted in every string inside it."""
    if isinstance(value, str):
        verdict = redact_secrets(value)
        return verdict.replacement if verdict.action == "replace" else value
    if isinstance(value, Mapping):
        return {k: _redact(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_redact(v) for v in value]
    return value


def _redact_result(info: ToolResultInfo) -> GuardrailResult:
    # The app's tools return dicts and lists; the harness detectors read only text.
    if isinstance(info.result, ToolReturn):
        return _redact_tool_return(info)
    cleaned = _redact(info.result)
    return GuardrailResult.replace(cleaned) if cleaned != info.result else GuardrailResult.allow()


def _has_placeholder(value: Any) -> bool:
    if isinstance(value, str):
        return PLACEHOLDER in value
    if isinstance(value, Mapping):
        return any(_has_placeholder(v) for v in value.values())
    if isinstance(value, list | tuple):
        return any(_has_placeholder(v) for v in value)
    return False


@dataclass
class RedactionGuard(AbstractCapability[Any]):
    """Refuses a call that would write a redaction placeholder over the real secret."""

    _: KW_ONLY
    id: str | None = "redaction_guard"

    async def after_tool_validate(
        self, ctx: RunContext[Any], *, call: ToolCallPart, tool_def: ToolDefinition, args: Any
    ) -> Any:
        if _has_placeholder(args):
            raise ToolFailed(
                f"The arguments contain a {PLACEHOLDER}…] placeholder. Secrets are hidden from "
                "you, so you can't write them back. Don't retry: tell the admin which edit to "
                "make themselves."
            )
        return args


def _record_injection(ctx: RunContext[Any], call: ToolCallPart, verdict: Any) -> None:
    deps = ctx.deps
    what = "allowed" if verdict.allowed else "withheld"
    with Session(deps.engine) as db:
        audit.record(
            db,
            deps.username,
            "assistant.injection",
            f"{call.tool_name}: {what}, risk {verdict.risk_level}"[:255],
        )


def safety() -> list[AbstractCapability[Any]]:
    return [
        PromptInjectionDefender(block_high_risk=True, on_detection=_record_injection),
        ToolGuardrail(result_guard=_redact_result, id="secret_redaction"),
        RedactionGuard(),
    ]


# -------------------------------------------------------------------------- robustness


def robustness(data_dir: Path) -> list[AbstractCapability[Any]]:
    return [
        RepairToolArguments(),
        ReportToolErrors(),
        DetectLoops(),
        ToolOutputLimits(
            bands=[Band(over=SPILL_OVER, action=Spill(then=Truncate()))],
            store=LocalFileOverflowStore(
                base_dir=data_dir / "assistant" / "tool-output", cleanup_after=SPILL_KEPT
            ),
        ),
        RetryOnModelErrors(),
        Caching(),
    ]


def limits(request_limit: int) -> list[AbstractCapability[Any]]:
    """Warn the model as it nears the reply's limit, then have it answer rather than fail."""
    return [WarnNearLimits(max_iterations=request_limit), WrapUpAtLimits(), AnnounceCurrentTime()]


# ----------------------------------------------------------------------------- long chats


def _identity(message: ModelMessage) -> tuple:
    """The same message again, also as a copy that compaction or a note has changed.

    A response keeps its time. A request can be given its own after it was first seen, so
    what it carries is what tells it apart.
    """
    if message.kind == "response":
        return ("response", message.timestamp)
    carried = tuple(
        part.timestamp
        for part in message.parts
        if isinstance(part, UserPromptPart | ToolReturnPart | RetryPromptPart)
    )
    return ("request", carried or tuple(part.part_kind for part in message.parts))


@dataclass
class Transcript(AbstractCapability[Any]):
    """Collects what a run adds to the chat before compaction can rewrite it.

    The history a model gets may be shortened or summarized; the admin still sees it all.
    """

    _: KW_ONLY
    id: str | None = "transcript"
    added: dict[tuple, ModelMessage] = field(default_factory=dict)

    def collect(self, messages: Sequence[ModelMessage], run_id: str | None) -> None:
        for message in messages:
            if run_id and message.run_id == run_id:
                key = _identity(message)
                self.added.setdefault(key, message)

    async def before_model_request(
        self, ctx: RunContext[Any], request_context: ModelRequestContext
    ) -> ModelRequestContext:
        self.collect(ctx.messages, ctx.run_id)
        return request_context


def compaction(model: Model, served: int | None = None) -> list[AbstractCapability[Any]]:
    """Once a chat fills most of the model's window: blank old tool results, then have the
    chat's own model summarize the older messages."""
    window = max(served, MIN_WINDOW) if served else model.context_window or UNKNOWN_WINDOW
    return [
        ClampOversizedMessages(max_part_chars=MAX_PART_CHARS),
        CompactionThreshold(fraction=COMPACT_AT, context_window=window),
        TieredCompaction(
            tiers=[
                ClearToolResults(keep_pairs=4),
                SummarizingCompaction(
                    keep_messages=KEPT_MESSAGES,
                    keep_tokens=int(window * KEEP_RECENT),
                    keep_user_messages=True,
                    keep_user_messages_max_chars=KEPT_MESSAGE_CHARS,
                ),
            ],
            target_fraction=COMPACT_TO,
            context_window=window,
        ),
    ]
