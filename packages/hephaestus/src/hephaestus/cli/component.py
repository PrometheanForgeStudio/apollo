"""`apollo component`: models, tools and dependencies."""

from __future__ import annotations

import argparse
import sys

from hephaestus import optin
from hephaestus.cli.output import emit

NAME = "component"
ORDER = 30  # place in `--help`


def add(subparsers) -> None:
    comp = subparsers.add_parser("component", help="Models, tools and dependencies: see, install, remove")
    csub = comp.add_subparsers(dest="component_cmd", required=True)
    cl = csub.add_parser("list", help="What is installed, what it costs, and how to get the rest")
    cl.add_argument("--json", action="store_true")
    agree = csub.add_parser("accept", help="Agree to the licence of a model that is off by default")
    agree.add_argument("id")
    agree.add_argument("--country", required=True, help="Two-letter code of the country you are in")
    agree.add_argument("--yes", action="store_true", help="You have read and agree to the terms")
    agree.add_argument("--json", action="store_true")
    revoke = csub.add_parser("revoke", help="Turn such a model off again")
    revoke.add_argument("id")
    revoke.add_argument("--json", action="store_true")
    for verb, what in (
        ("install", "Download and set up one component"),
        ("remove", "Delete a model Apollo downloaded"),
    ):
        action = csub.add_parser(verb, help=what)
        action.add_argument("id")
        action.add_argument("--yes", action="store_true", help="you have agreed to the size, source and licence")
        action.add_argument("--json", action="store_true")


def run(args: argparse.Namespace) -> int:
    from dataclasses import asdict

    from hephaestus.components import installer as components

    if args.component_cmd == "list":
        rows = [asdict(c) for c in components.catalog()]
        emit(rows, args.json, "\n".join(f"{r['id']:<20} {'installed' if r['installed'] else 'missing'}" for r in rows))
        return 0
    if args.component_cmd == "revoke":
        optin.revoke(args.id)
        emit({"ok": True, "component": asdict(components.get(args.id))}, args.json, f"{args.id}: off")
        return 0
    if args.component_cmd == "accept":
        terms = components.warnings().get(args.id)
        if terms is None:
            emit(
                {"ok": False, "error": f"{args.id} has no licence to approve"},
                args.json,
                f"✗ {args.id} has no licence to approve",
            )
            return 1
        if not args.yes:
            print(f"{terms.terms}\n  licence: {terms.licence_url}")
            if (
                not sys.stdin.isatty()
                or input(f"Are you in {args.country.upper()}, and do you agree? [y/N] ").strip().lower() != "y"
            ):
                print("not done; pass --yes once you agree")
                return 1
        try:
            optin.accept(args.id, args.country, terms)
        except ValueError as e:
            emit({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
            return 1
        emit(
            {"ok": True, "component": asdict(components.get(args.id))},
            args.json,
            f"{args.id}: agreed; it can be installed",
        )
        return 0
    c = components.get(args.id)
    if not args.yes:
        size = f", {c.size_gb:g} GB" if c.size_gb and args.component_cmd == "install" else ""
        print(f"{args.component_cmd} {c.name}{size}\n  source: {c.source}\n  licence: {c.licence or 'its own'}")
        if c.command and args.component_cmd == "install":
            print(f"  runs: {c.command}")
        if not sys.stdin.isatty() or input("Continue? [y/N] ").strip().lower() != "y":
            print("not done; pass --yes once you agree")
            return 1
    done = (components.install if args.component_cmd == "install" else components.remove)(args.id)
    state = "installed" if done.installed else "removed" if args.component_cmd == "remove" else "not installed"
    emit({"ok": True, "component": asdict(done)}, args.json, f"{done.id}: {state}")
    return 0 if args.component_cmd == "remove" or done.installed else 1
