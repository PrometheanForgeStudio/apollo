"""`apollo blender-helpers`: scripts for working in Blender by hand."""

from __future__ import annotations

import argparse

from muse import blender_helpers
from hephaestus.cli.output import emit

NAME = "blender-helpers"
ORDER = 70  # place in `--help`


def add(subparsers) -> None:
    bh = subparsers.add_parser("blender-helpers", help="Scripts for working on a model in Blender by hand")
    bh.add_argument("--json", action="store_true")


def run(args: argparse.Namespace) -> int:
    found = blender_helpers.catalog()
    emit(found, args.json, "\n".join(f"{h['script']:34} {h['mode']:9} {h['does']}" for h in found["helpers"]))
    return 0
