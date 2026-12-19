"""Print every `python -m tools` command and its options as JSON.

The Studio web app (`studio/`) reads this to draw a form for each command, so a new
command or option shows up there without touching the web app.

    python -m tools.lib.schema
"""

import argparse
import json
import sys
from typing import Any

from tools.lib.cli import build_parser


def _jsonable(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    return str(value)


def _option(action: argparse.Action) -> dict:
    if isinstance(action, (argparse._StoreTrueAction, argparse._StoreFalseAction)):
        kind = "flag"
    elif isinstance(action, argparse._AppendAction):
        kind = "list"
    elif action.choices is not None:
        kind = "choice"
    elif action.type in (int, float):
        kind = "number"
    else:
        kind = "text"
    nargs = action.nargs
    return {
        "dest": action.dest,
        "flag": max(action.option_strings, key=len) if action.option_strings else None,
        "positional": not action.option_strings,
        "kind": kind,
        "help": action.help if action.help != argparse.SUPPRESS else None,
        "default": _jsonable(action.default) if action.default is not argparse.SUPPRESS else None,
        "choices": _jsonable(list(action.choices)) if action.choices is not None else None,
        "required": bool(action.required) or (not action.option_strings and nargs not in ("?", "*")),
        "nargs": nargs if isinstance(nargs, (int, str)) else None,
        "metavar": _jsonable(action.metavar),
        "integer": action.type is int,
    }


def _subcommands(parser: argparse.ArgumentParser) -> tuple[argparse._SubParsersAction | None, list[dict]]:
    sub_action = None
    options = []
    for action in parser._actions:
        if isinstance(action, argparse._HelpAction):
            continue
        if isinstance(action, argparse._SubParsersAction):
            sub_action = action
            continue
        options.append(_option(action))
    return sub_action, options


def describe(parser: argparse.ArgumentParser, path: list[str], help_text: str | None = None) -> dict:
    sub_action, options = _subcommands(parser)
    node: dict = {
        "name": path[-1] if path else parser.prog,
        "path": path,
        "help": help_text,
        "description": parser.description,
        "options": options,
        "commands": [],
    }
    if sub_action is not None:
        helps = {choice.dest: choice.help for choice in sub_action._choices_actions}
        for name, child in sub_action.choices.items():
            node["commands"].append(describe(child, path + [name], helps.get(name)))
    return node


def schema() -> dict:
    return describe(build_parser(), [])


if __name__ == "__main__":
    json.dump(schema(), sys.stdout, indent=1 if "--pretty" in sys.argv else None)
    sys.stdout.write("\n")
