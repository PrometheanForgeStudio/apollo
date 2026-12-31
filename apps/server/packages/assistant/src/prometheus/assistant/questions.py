"""An external agent's question (an ACP form elicitation) as the chat's question card.

The agent sends a flat form. Each field is one question; a free text field named after a
choice field (``q0__other``, ``question_0_custom``) is that question's "other" answer.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from prometheus.assistant import history

QUESTIONS = 20
OPTIONS = 100
CHARS = 2000


class Given(Protocol):
    """One answer from the card."""

    header: str
    selected: list[str]
    custom: str | None


@dataclass
class Field:
    key: str
    kind: str  # "string", "number", "integer", "boolean" or "array"
    question: history.ChatQuestion
    values: dict[str, Any]
    """What the agent gets for each label."""
    other: str | None = None
    """The free text field beside a choice."""

    def content(self, given: Given) -> dict[str, Any]:
        written = (given.custom or "").strip()
        if written and self.other:
            return {self.other: written}
        if written and not self.values:
            try:
                number = {"number": float, "integer": int}.get(self.kind)
                return {self.key: number(written) if number else written}
            except ValueError:
                return {}
        picked = [self.values[label] for label in given.selected if label in self.values]
        if not picked:
            return {}
        return {self.key: picked if self.kind == "array" else picked[0]}


def _clip(text: str, limit: int = CHARS) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _options(prop: Any) -> list[tuple[Any, str, str | None]]:
    """(value, label, description) of a field with choices."""
    if prop.type == "boolean":
        return [(True, "Yes", None), (False, "No", None)]
    source = getattr(prop, "items", None) if prop.type == "array" else prop
    titled = getattr(source, "one_of" if prop.type == "string" else "any_of", None)
    if titled:
        return [(o.const, o.title or str(o.const), o.description) for o in titled]
    return [(value, str(value), None) for value in getattr(source, "enum", None) or []]


def fields(message: str, schema: Any) -> list[Field]:
    """The form as questions, or nothing when the card can't show it."""
    properties = dict(getattr(schema, "properties", None) or {})
    found: list[Field] = []
    headers: set[str] = set()
    for key, prop in properties.items():
        if prop.type not in ("string", "number", "integer", "boolean", "array"):
            return []
        options = _options(prop)
        if len(options) > OPTIONS or (prop.type == "array" and not options):
            return []
        beside = next(
            (f for f in found if f.values and not f.other and key.startswith(f"{f.key}_")), None
        )
        if beside and prop.type == "string" and not options:
            beside.other = key
            beside.question.custom = True
            continue
        labels: dict[str, Any] = {}
        shown = []
        for value, label, description in options:
            label = _clip(label, 200)
            while label in labels:
                label += " "
            labels[label] = value
            shown.append(history.ChatOption(label=label, description=description))
        header = _clip(prop.description or f"Question {len(found) + 1}", 90)
        while header in headers:
            header += " "
        headers.add(header)
        question = history.ChatQuestion(
            header=header,
            question=_clip(prop.title or message),
            options=shown,
            multi_select=prop.type == "array",
            custom=not shown,
        )
        found.append(Field(key, prop.type, question, labels))
    return found if len(found) <= QUESTIONS else []


def content(asked: list[Field], answers: list[Given]) -> dict[str, Any]:
    by_header = {a.header: a for a in answers}
    found: dict[str, Any] = {}
    for field in asked:
        if given := by_header.get(field.question.header):
            found |= field.content(given)
    return found


def told(asked: list[Field], answers: list[Given]) -> str:
    """The answers as the chat keeps them."""
    by_header = {a.header: a for a in answers}
    lines = []
    for field in asked:
        given = by_header.get(field.question.header)
        said = given and ((given.custom or "").strip() or ", ".join(given.selected))
        lines.append(f"{field.question.question}: {said or '-'}")
    return "\n".join(lines)
