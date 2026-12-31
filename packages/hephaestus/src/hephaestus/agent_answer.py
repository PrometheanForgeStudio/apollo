"""The shape an agent step's reply must have: any text, one of a list, or JSON matching a schema.

The pipeline core is stdlib-only, so a schema is checked here, and one that asks for more than is
checked is refused before the run instead of passing replies it never looked at.
"""

from __future__ import annotations

import json
import re

ANSWERS = ("text", "choice", "json")

_TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "number": (int, float),
          "integer": int, "null": type(None)}
_CHECKED = {"type", "properties", "required", "additionalProperties", "items", "enum"}
_NOTES = {"title", "description", "$schema", "default", "examples"}  # say nothing to check


def options(text: str) -> list[str]:
    """The choices, one to a line."""
    return list(dict.fromkeys(line.strip() for line in text.splitlines() if line.strip()))


def _schema_problem(schema: object, at: str) -> str | None:
    if not isinstance(schema, dict):
        return f"{at} is not an object"
    if unknown := sorted(set(schema) - _CHECKED - _NOTES):
        return f"{at} uses {', '.join(unknown)}; only {', '.join(sorted(_CHECKED))} are checked"
    kinds = schema.get("type", [])
    if any(k not in _TYPES for k in (kinds if isinstance(kinds, list) else [kinds])):
        return f"{at}.type is not one of {', '.join(_TYPES)}"
    if not isinstance(schema.get("properties", {}), dict):
        return f"{at}.properties is not an object"
    required = schema.get("required", [])
    if not isinstance(required, list) or not all(isinstance(name, str) for name in required):
        return f"{at}.required is not a list of names"
    if not isinstance(schema.get("enum", []), list):
        return f"{at}.enum is not a list"
    if not isinstance(schema.get("additionalProperties", True), bool):
        return f"{at}.additionalProperties is not true or false"
    inner = [(f"{at}.{name}", sub) for name, sub in schema.get("properties", {}).items()]
    if "items" in schema:
        inner.append((f"{at}.items", schema["items"]))
    return next((found for name, sub in inner if (found := _schema_problem(sub, name))), None)


def schema_of(text: str) -> dict:
    """The schema a setting holds. Raises ValueError saying what is wrong with it."""
    try:
        schema = json.loads(text)
    except ValueError as exc:
        raise ValueError(f"the schema is not JSON: {exc}") from exc
    if problem := _schema_problem(schema, "schema"):
        raise ValueError(problem)
    return schema


def problem(answer: str, choices: str, schema: str) -> str | None:
    """What is wrong with these settings, or None."""
    if answer == "choice" and len(options(choices)) < 2:
        return "a choice needs at least two choices, one to a line"
    if answer == "json":
        try:
            schema_of(schema)
        except ValueError as exc:
            return str(exc)
    return None


def asked(answer: str, choices: str, schema: str) -> str:
    """What the agent is told about the shape of its reply."""
    if answer == "choice":
        return "Reply with exactly one of these lines and nothing else:\n" + "\n".join(options(choices))
    if answer == "json":
        return f"Reply with JSON only, no other words, matching this JSON schema:\n{schema.strip()}"
    return ""


def _mismatch(value: object, schema: dict, at: str) -> str | None:
    kinds = schema.get("type")
    if kinds is not None:
        kinds = kinds if isinstance(kinds, list) else [kinds]
        # To Python true is an int; to JSON it is no number.
        if not any(isinstance(value, _TYPES[k]) and (k == "boolean" or not isinstance(value, bool))
                   for k in kinds):
            return f"{at} is not of type {' or '.join(kinds)}"
    if "enum" in schema and not any(value == e and type(value) is type(e) for e in schema["enum"]):
        return f"{at} is not one of {json.dumps(schema['enum'])}"
    if isinstance(value, dict):
        known = schema.get("properties", {})
        if missing := [name for name in schema.get("required", []) if name not in value]:
            return f"{at} lacks {', '.join(missing)}"
        if schema.get("additionalProperties") is False and (extra := sorted(set(value) - set(known))):
            return f"{at} has {', '.join(extra)}, which the schema does not allow"
        inner = [(f"{at}.{name}", value[name], sub) for name, sub in known.items() if name in value]
    elif isinstance(value, list) and "items" in schema:
        inner = [(f"{at}[{i}]", item, schema["items"]) for i, item in enumerate(value)]
    else:
        inner = []
    return next((found for name, item, sub in inner if (found := _mismatch(item, sub, name))), None)


def read(reply: str, answer: str, choices: str, schema: str) -> str:
    """The reply in its shape: the choice as written in the list, or the JSON laid out.

    Raises ValueError saying why the reply does not fit.
    """
    if answer == "choice":
        said = reply.strip().strip("\"'`*. ").casefold()
        for option in options(choices):
            if said in (option.casefold(), option.strip("\"'`*. ").casefold()):
                return option
        raise ValueError(f"the reply is not one of the choices: {reply.strip()[:200]!r}")
    if answer == "json":
        fenced = re.findall(r"```(?:json)?[ \t]*\n(.*?)```", reply, re.DOTALL)
        try:
            value = json.loads(fenced[0] if len(fenced) == 1 else reply.strip())
        except ValueError as exc:
            raise ValueError(f"the reply is not JSON: {exc}") from exc
        if found := _mismatch(value, schema_of(schema), "reply"):
            raise ValueError(found)
        return json.dumps(value, indent=2, ensure_ascii=False)
    return reply
