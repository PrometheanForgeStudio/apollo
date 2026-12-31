"""`apollo market`: models on Sketchfab and Poly Pizza."""

from __future__ import annotations

import argparse

from muse import market
from hephaestus.cli.output import emit

NAME = "market"
ORDER = 60  # place in `--help`


def add(subparsers) -> None:
    mk = subparsers.add_parser("market", help="Models on Sketchfab and Poly Pizza")
    mks = mk.add_subparsers(dest="market_cmd", required=True).add_parser("search", help="Search downloadable models")
    mks.add_argument("--source", default="sketchfab", choices=market.SOURCES)
    mks.add_argument("--query", required=True)
    mks.add_argument("--json", action="store_true")


def run(args: argparse.Namespace) -> int:
    try:
        results = market.search(args.source, args.query)
    except (OSError, ValueError) as e:
        emit({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
        return 1
    emit(
        {"results": results},
        args.json,
        "\n".join(f"{r['id']:<34} {r['licence']:<14} {r['name']}" for r in results) or "Nothing.",
    )
    return 0
