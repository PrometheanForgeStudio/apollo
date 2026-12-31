"""`apollo asset`: the asset library, one module for each kind of work on it."""

from __future__ import annotations

import argparse
from importlib import import_module

from hephaestus import profile
from hephaestus.assets import Library
from muse.cli.asset import approvals, files, notes, records
from muse.cli.asset import run as versions

NAME = "asset"
ORDER = 160  # place in `--help`
_APP = tuple(import_module(module) for module in profile.current().asset_commands)
_HANDLERS = {
    command: module for module in (records, versions, *_APP, notes, files, approvals) for command in module.COMMANDS
}


def add(subparsers) -> None:
    asset = subparsers.add_parser("asset", help="The asset library: create, run pipelines, inspect, export")
    asub = asset.add_subparsers(dest="asset_cmd", required=True)
    records.add(asub)
    versions.add(asub)
    for module in _APP:
        module.add(asub)
    records.add_delete(asub)
    notes.add(asub)
    files.add(asub)
    approvals.add(asub)


def run(args: argparse.Namespace) -> int:
    return _HANDLERS[args.asset_cmd].run(args, Library())
