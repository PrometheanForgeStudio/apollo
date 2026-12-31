"""The commands, one module for each.

Read commands take --json and print one JSON document (the web app reads these). `asset run`
is long: the web app starts it as a job, and its log is the run's progress.

A command module has `NAME`, `ORDER`, `add(subparsers)` and `run(args)`. The engine's are in this
package; the app's profile names the packages with more.
"""

from __future__ import annotations

import argparse
from importlib import import_module
from pkgutil import iter_modules

from hephaestus import profile
from hephaestus.cli.output import emit


def commands() -> list:
    """The command modules of the engine and of the app's packages, in the order `--help` lists them."""
    found = []
    for package in (__name__, *profile.current().command_packages):
        modules = (import_module(f"{package}.{info.name}") for info in iter_modules(import_module(package).__path__))
        found += [module for module in modules if hasattr(module, "NAME")]
    return sorted(found, key=lambda module: module.ORDER)


def add_parsers(subparsers) -> None:
    for command in commands():
        command.add(subparsers)


def _load_packs() -> None:
    from hephaestus import workflow as workflows
    from hephaestus.assets import Library

    workflows.load_packs(profile.current().project_folder(Library().root))


def handle(args: argparse.Namespace) -> int:
    if args.domain in ("asset", "workflow", "nodes", "comfy"):
        _load_packs()
    try:
        return {command.NAME: command for command in commands()}[args.domain].run(args)
    except (KeyError, ValueError, RuntimeError, NotImplementedError, OSError) as e:
        # Expected refusals (no such asset, bad value) answer in the caller's format, not a traceback.
        message = str(e.args[0]) if isinstance(e, KeyError) and e.args else str(e)
        if type(e).__name__ == "AssetNotFound":
            message = f"not found: {message}"
        emit({"ok": False, "error": message}, getattr(args, "json", False), f"✗ {message}")
        return 1
