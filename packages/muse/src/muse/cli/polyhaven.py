"""`apollo polyhaven`: free textures, models and HDRIs."""

from __future__ import annotations

import argparse

from muse import polyhaven
from hephaestus.cli.output import emit

NAME = "polyhaven"
ORDER = 50  # place in `--help`


def add(subparsers) -> None:
    ph = subparsers.add_parser("polyhaven", help="Free CC0 textures, models and HDRIs")
    phc = ph.add_subparsers(dest="polyhaven_cmd", required=True)
    phf = phc.add_parser("fetch", help="Download one into a model's build scripts folder")
    phf.add_argument("id")
    phf.add_argument("--asset", required=True)
    phf.add_argument("--resolution", default="1k", choices=("1k", "2k", "4k"))
    phf.add_argument("--json", action="store_true")
    phs = phc.add_parser("search", help="Search polyhaven.com")
    phs.add_argument("--query", required=True)
    phs.add_argument("--type", default="textures", choices=("textures", "models", "hdris"))
    phs.add_argument("--json", action="store_true")


def _fetch(args: argparse.Namespace) -> int:
    from hephaestus.assets import AssetNotFound, Library

    try:
        library = Library()
        library.get(args.asset)
        into = library.asset_dir(args.asset) / "scripts" / "polyhaven" / args.resolution
        got = polyhaven.fetch(args.id, args.resolution, into)
    except (OSError, ValueError, AssetNotFound) as e:
        emit({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
        return 1
    emit(got, args.json, "\n".join(got["paths"].values()))
    return 0


def run(args: argparse.Namespace) -> int:
    if args.polyhaven_cmd == "fetch":
        return _fetch(args)
    try:
        results = polyhaven.search(args.query, args.type)
    except (OSError, ValueError) as e:
        emit({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
        return 1
    emit({"results": results}, args.json, "\n".join(f"{r['id']:<32} {r['name']}" for r in results) or "Nothing.")
    return 0
