"""`<app> catalog`: the catalogs from a terminal, for the person at the machine."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from prometheus import catalog, features
from prometheus.config import Settings
from prometheus.identity import APP
from prometheus.sources import SourceError

AGENTS = {
    "claude": (".claude", "skills"),
    "agents": (".agents", "skills"),  # Codex, Cursor, Copilot, OpenCode and others read it
    "antigravity": (".gemini", "config", "skills"),
}
"""Where each agent keeps the person's own skills, under the home folder."""


def add(commands: argparse._SubParsersAction) -> None:
    parser = commands.add_parser("catalog", help="skills, plugins and MCP servers added to the app")
    parser.add_argument(
        "--data-dir", type=Path, help=f"folder of the app's data ({APP.env_prefix}DATA_DIR)"
    )
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("list", help="what is installed")
    new = sub.add_parser("add", help="fetch and show an item; --yes installs it")
    new.add_argument("kind", help="skills, plugins or mcp")
    new.add_argument("address", help="a Git repository or a folder")
    new.add_argument("ref", nargs="?", default="", help="a branch, tag or commit")
    new.add_argument("--name", default="")
    new.add_argument("--yes", action="store_true", help="you have read it and trust it")
    sub.add_parser("update", help="update every item now")
    for action, text in (("rollback", "go back and stay"), ("remove", "take it out")):
        one = sub.add_parser(action, help=text)
        one.add_argument("kind")
        one.add_argument("name")
    out = sub.add_parser("export", help="copy the skills to one of your own agents")
    out.add_argument("agent", choices=sorted(AGENTS))


def run(args: argparse.Namespace) -> int:
    features.parts()  # registers the kinds
    data_dir = args.data_dir or Settings().data_dir
    try:
        if args.action == "list":
            for item in catalog.items(data_dir):
                note = f" held: {item.held.why}" if item.held else ""
                note += " (pinned)" if item.pinned else ""
                print(f"{item.kind}/{item.name} {item.commit[:10]} {item.state}{note}")
        elif args.action == "add":
            plan = catalog.inspect(data_dir, args.kind, args.address, args.ref, args.name)
            print(
                f"{plan.name}: {plan.files} files, licence: {plan.licence}, at {plan.commit[:10]}"
            )
            for entry in plan.entries:
                print(f"  {entry.type}: {entry.name}")
            if not args.yes:
                print("Not installed. Read it, then run again with --yes.")
                return 0
            catalog.install(data_dir, plan.hash)
            print("Installed.")
        elif args.action == "update":
            for kind, name, outcome in catalog.update_all(data_dir):
                print(f"{kind}/{name}: {outcome}")
        elif args.action == "rollback":
            catalog.rollback(data_dir, args.kind, args.name)
        elif args.action == "remove":
            catalog.remove(data_dir, args.kind, args.name)
        else:
            into = Path.home().joinpath(*AGENTS[args.agent])
            written, kept = catalog.export(data_dir, into)
            print(f"{len(written)} skills written to {into}")
            if kept:
                print(f"Left alone, you have your own: {', '.join(kept)}")
    except SourceError as error:
        print(error, file=sys.stderr)
        return 1
    return 0
