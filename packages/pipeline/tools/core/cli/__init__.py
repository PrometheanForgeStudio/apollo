"""The studio core's commands, one module for each.

Read commands take --json and print one JSON document (the web app reads these). `asset run`
is long: the web app starts it as a job, and its log is the run's progress.

A command module has `NAME`, `add(subparsers)` and `run(args)`, and is listed in `COMMANDS`.
"""

from __future__ import annotations

import argparse

from tools.core.cli import (
    addon,
    asset,
    benchmark,
    blender,
    blender_helpers,
    comfy,
    component,
    hardware,
    market,
    nodes,
    pipeline,
    polyhaven,
    provider,
    qa,
    upgrade,
    workflow,
)
from tools.core.cli.output import emit

# The order is the one `--help` lists them in.
COMMANDS = (
    hardware,
    provider,
    component,
    addon,
    polyhaven,
    market,
    blender_helpers,
    pipeline,
    workflow,
    nodes,
    comfy,
    blender,
    upgrade,
    benchmark,
    qa,
    asset,
)
DOMAINS = {command.NAME: command for command in COMMANDS}


def add_parsers(subparsers) -> None:
    for command in COMMANDS:
        command.add(subparsers)


def _load_packs() -> None:
    from tools.core import publish
    from tools.core import workflow as workflows
    from tools.core.assets import Library

    workflows.load_packs(publish.project_folder(Library().root))


def handle(args: argparse.Namespace) -> int:
    if args.domain in ("asset", "workflow", "nodes", "comfy"):
        _load_packs()
    try:
        return DOMAINS[args.domain].run(args)
    except (KeyError, ValueError, RuntimeError, NotImplementedError, OSError) as e:
        # Expected refusals (no such asset, bad value) answer in the caller's format, not a traceback.
        message = str(e.args[0]) if isinstance(e, KeyError) and e.args else str(e)
        if type(e).__name__ == "AssetNotFound":
            message = f"not found: {message}"
        emit({"ok": False, "error": message}, getattr(args, "json", False), f"✗ {message}")
        return 1
