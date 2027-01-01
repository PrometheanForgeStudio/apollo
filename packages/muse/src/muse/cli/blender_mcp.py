"""`apollo blender-mcp`: the Blender Lab MCP server, and the Blender that serves it."""

from __future__ import annotations

import argparse
import json

from hephaestus.cli.output import emit
from muse.models.blender_mcp import install as blender_mcp

NAME = "blender-mcp"
ORDER = 71  # place in `--help`


def add(subparsers) -> None:
    p = subparsers.add_parser("blender-mcp", help="The Blender MCP server: is it installed, open Blender with it")
    p.add_argument("action", choices=["open", "status"])
    p.add_argument("--json", action="store_true")


def run(args: argparse.Namespace) -> int:
    try:
        found = blender_mcp.status() if args.action == "status" else blender_mcp.open_blender()
    except (ValueError, OSError) as e:
        emit({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
        return 1
    emit(found, args.json, json.dumps(found))
    return 0
