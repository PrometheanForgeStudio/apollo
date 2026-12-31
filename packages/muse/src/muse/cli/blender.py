"""`apollo blender`: run an agent's build script."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from muse import build_scripts
from hephaestus.cli.output import emit

NAME = "blender"
ORDER = 120  # place in `--help`


def add(subparsers) -> None:
    bl = subparsers.add_parser("blender", help="Run an agent's build script in a background Blender")
    bl.add_argument("asset_id")
    bl.add_argument("code_file", help="The script; a copy is kept in the asset's scripts folder")
    bl.add_argument("--name", default="script")
    bl.add_argument("--start", default="", help="new, or a version; default: go on from the last run")
    bl.add_argument("--no-look", action="store_true", help="Render no pictures")
    bl.add_argument("--json", action="store_true")


def run(args: argparse.Namespace) -> int:
    from hephaestus.assets import AssetNotFound, Library

    try:
        data = build_scripts.run(
            Library(),
            args.asset_id,
            args.name,
            Path(args.code_file).read_text(encoding="utf-8"),
            args.start,
            not args.no_look,
        )
    except AssetNotFound:
        emit({"ok": False, "error": f"no asset or version {args.asset_id} {args.start}"}, args.json, "✗ not found")
        return 1
    except (ValueError, OSError, RuntimeError) as e:  # RuntimeError: another run holds the lock
        emit({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
        return 1
    emit(data, args.json, json.dumps(data))
    return 0
