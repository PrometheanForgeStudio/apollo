"""The approval gates of versions."""

from __future__ import annotations

import argparse

from hephaestus.approvals import APPROVED, PENDING, REJECTED, pending_approvals, set_approval
from hephaestus.assets import AssetNotFound, Library
from hephaestus.cli.output import emit

COMMANDS = ("approve", "approvals")


def add(asub) -> None:
    aap = asub.add_parser("approve", help="Approve or reject an approval gate on a version")
    aap.add_argument("id")
    aap.add_argument("version")
    aap.add_argument("stage", help="The stage id whose gate to decide")
    aap.add_argument("--approve", action="store_true", help="Approve the gate")
    aap.add_argument("--reject", action="store_true", help="Reject the gate")
    aap.add_argument("--note", default="", help="Note recorded with the decision")
    aap.add_argument("--json", action="store_true", help="Print the result as JSON")
    aal = asub.add_parser("approvals", help="List a version's pending approval gates")
    aal.add_argument("--asset", help="Asset id (required unless --all)")
    aal.add_argument("--version", help="Default: latest version")
    aal.add_argument("--all", action="store_true", help="Pending approvals across every asset in the library")
    aal.add_argument("--json", action="store_true", help="Print the result as JSON")


def run(args: argparse.Namespace, lib: Library) -> int:
    cmd = args.asset_cmd
    if cmd == "approve":
        if args.approve == args.reject:
            emit(
                {"ok": False, "error": "pass exactly one of --approve or --reject"},
                args.json,
                "✗ pass exactly one of --approve or --reject",
            )
            return 1
        try:
            record = lib.get_version(args.id, args.version)
        except AssetNotFound:
            emit(
                {"ok": False, "error": f"version {args.version} of {args.id} not found"},
                args.json,
                f"✗ version {args.version} of {args.id} not found",
            )
            return 1
        gate = next((a for a in record.get("approvals", []) if a.get("stage_id") == args.stage), None)
        if gate is None or gate.get("state") != PENDING:
            message = f"{args.stage} has no decision waiting on {args.id} {args.version}"
            emit({"ok": False, "error": message}, args.json, f"✗ {message}")
            return 1
        state = APPROVED if args.approve else REJECTED
        set_approval(record, args.stage, gate.get("when", "before"), state, args.note or None)
        if state == REJECTED:
            record["status"] = "rejected"
            record["stages"].setdefault(args.stage, {}).update(status="rejected")
        lib.save_version(record)
        emit(
            {"ok": True, "id": args.id, "version": args.version, "stage": args.stage, "state": state},
            args.json,
            f"{args.stage}: {'approved' if args.approve else 'rejected'}",
        )
        return 0
    if cmd == "approvals":
        if args.all:
            if args.asset:
                emit(
                    {"ok": False, "error": "pass either --asset or --all, not both"},
                    args.json,
                    "✗ pass either --asset or --all, not both",
                )
                return 1
            out = []
            for asset in lib.list():
                for version in asset.get("versions", []):
                    try:
                        pend = lib.pending_approvals(asset["id"], version)
                    except AssetNotFound:
                        continue
                    for a in pend:
                        out.append({**a, "asset": asset["id"], "asset_name": asset["name"], "version": version})
            emit(
                {"pending": out},
                args.json,
                "\n".join(f"{o['asset']} {o['version']} {o['stage_id']} ({o['when']}): awaiting approval" for o in out)
                or "No pending approvals",
            )
            return 0
        if not args.asset:
            emit({"ok": False, "error": "give --asset, or use --all"}, args.json, "✗ give --asset, or use --all")
            return 1
        try:
            if args.version:
                record = lib.get_version(args.asset, args.version)
            else:
                record = lib.summary(args.asset)
                latest = record.get("latest_version") or {}
                version = latest.get("version")
                if not version:
                    emit(
                        {"ok": False, "error": f"no versions for {args.asset}"},
                        args.json,
                        f"✗ no versions for {args.asset}",
                    )
                    return 1
                record = lib.get_version(args.asset, version)
        except AssetNotFound:
            emit({"ok": False, "error": f"asset {args.asset} not found"}, args.json, f"✗ asset {args.asset} not found")
            return 1
        data = {"asset": args.asset, "version": record["version"], "pending": pending_approvals(record)}
        emit(
            data,
            args.json,
            "\n".join(f"{a['stage_id']} ({a['when']}): awaiting approval" for a in data["pending"])
            or "No pending approvals",
        )
        return 0
    return 1
