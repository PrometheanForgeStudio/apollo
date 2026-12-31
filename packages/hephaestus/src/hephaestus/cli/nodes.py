"""`apollo nodes`: custom node packs and their approval."""

from __future__ import annotations

import argparse

from hephaestus.cli.output import emit

NAME = "nodes"
ORDER = 100  # place in `--help`


def add(subparsers) -> None:
    nd = subparsers.add_parser("nodes", help="Custom node packs and their approval")
    ndsub = nd.add_subparsers(dest="nodes_cmd", required=True)
    ndl = ndsub.add_parser("list", help="The packs, their files and whether they are approved")
    ndl.add_argument("--json", action="store_true")
    nda = ndsub.add_parser("approve", help="Approve a pack's files to run, as they are now")
    nda.add_argument("name")
    nda.add_argument("--hash", required=True, help="The hash `nodes list` shows")
    nda.add_argument("--json", action="store_true")
    ndr = ndsub.add_parser("revoke", help="Take a pack's approval back")
    ndr.add_argument("name")
    ndr.add_argument("--json", action="store_true")


def run(args: argparse.Namespace) -> int:
    from hephaestus import nodes

    if args.nodes_cmd == "list":
        rows = [nodes.describe(p) for p in nodes.PACKS.values()]
        emit(
            {"ok": True, "packs": rows},
            args.json,
            "\n".join(
                f"{r['name']:<20} {'approved' if r['approved'] else 'not approved'}  {r['hash']}  {r['problem']}"
                for r in rows
            )
            or "No node packs.",
        )
        return 0
    pack = nodes.PACKS.get(args.name)
    try:
        if pack is None:
            raise ValueError(f"no node pack {args.name}")
        if args.nodes_cmd == "approve":
            nodes.approve(pack, args.hash)
        else:
            nodes.revoke(pack)
    except ValueError as e:
        emit({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
        return 1
    emit(
        {"ok": True, "pack": nodes.describe(pack)},
        args.json,
        f"{pack.name}: {'approved' if args.nodes_cmd == 'approve' else 'not approved'}",
    )
    return 0
