"""`apollo asset`: the asset library, one module for each kind of work on it."""

from __future__ import annotations

import argparse

from tools.core.assets import Library
from tools.core.cli.asset import approvals, files, game, notes, records
from tools.core.cli.asset import run as versions

NAME = "asset"
_HANDLERS = {
    command: module for module in (records, versions, game, notes, files, approvals) for command in module.COMMANDS
}


def add(subparsers) -> None:
    asset = subparsers.add_parser("asset", help="The asset library: create, run pipelines, inspect, export")
    asub = asset.add_subparsers(dest="asset_cmd", required=True)
    records.add(asub)
    versions.add(asub)
    game.add(asub)
    records.add_delete(asub)
    notes.add(asub)
    files.add(asub)
    approvals.add(asub)


def run(args: argparse.Namespace) -> int:
    return _HANDLERS[args.asset_cmd].run(args, Library())
