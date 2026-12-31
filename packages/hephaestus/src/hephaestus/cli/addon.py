"""`apollo addon`: other people's tools, pinned to a commit."""

from __future__ import annotations

import argparse
import subprocess

from hephaestus import addons
from hephaestus.cli.output import emit

NAME = "addon"
ORDER = 40  # place in `--help`


def add(subparsers) -> None:
    addon = subparsers.add_parser("addon", help="Add-ons: other people's tools, pinned to a commit")
    asubs = addon.add_subparsers(dest="addon_cmd", required=True)
    asubs.add_parser("list", help="Installed add-ons and their tools").add_argument("--json", action="store_true")
    aa = asubs.add_parser("add", help="Show what installing <git url>@<commit> would do; --yes installs it")
    aa.add_argument("source")
    aa.add_argument("--yes", action="store_true", help="you have read the plan and trust this code")
    aa.add_argument("--json", action="store_true")
    ar = asubs.add_parser("remove", help="Delete an installed add-on")
    ar.add_argument("id")
    ar.add_argument("--json", action="store_true")


def run(args: argparse.Namespace) -> int:
    try:
        if args.addon_cmd == "add":
            done = addons.add(args.source, confirm=args.yes)
            plan = done["plan"]
            said = (
                f"installed {plan['id']}"
                if done["installed"]
                else f"{plan['name']} {plan['version']} by {plan['author']}, {plan['licence']}\n"
                f"setup: {' '.join(plan['setup']) or 'none'}\n{plan['warning']}\nRun again with --yes to install."
            )
            emit({"ok": True, **done}, args.json, said)
        elif args.addon_cmd == "remove":
            addons.remove(args.id)
            emit({"ok": True, "removed": args.id}, args.json, f"removed {args.id}")
        else:
            found = addons.installed()
            emit(
                found,
                args.json,
                "\n".join(f"{a['id']}: {a['name']} {a['version']} ({a['tier']})" for a in found)
                or "no add-on installed",
            )
    except (ValueError, OSError, subprocess.SubprocessError) as e:
        emit({"ok": False, "error": str(e)}, args.json, f"error: {e}")
        return 1
    return 0
