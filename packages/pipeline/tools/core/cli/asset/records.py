"""Assets themselves: create, list, show, change and delete."""

from __future__ import annotations

import argparse
import json
import sys

from tools.core import batch, notes, outputs
from tools.core.assets import AssetNotFound, Library
from tools.core.cli.asset.exports import publish_to, publishing
from tools.core.cli.output import emit, json_object

COMMANDS = ("new", "list", "show", "set", "defaults", "derive", "batch", "delete")


def add(asub) -> None:
    an = asub.add_parser("new", help="Create an asset")
    an.add_argument("name")
    an.add_argument("--category", default="prop")
    an.add_argument("--engine", default="godot", choices=("godot", "unreal", "unity", "generic"))
    an.add_argument("--brief", default="")
    an.add_argument("--json", action="store_true")
    al = asub.add_parser("list", help="Every asset with its latest version")
    al.add_argument("--json", action="store_true")
    aset = asub.add_parser("set", help="Change an asset's name, category, tags, brief, target, tier, kind or style")
    aset.add_argument("id")
    aset.add_argument("--changes", required=True, help="a JSON object")
    aset.add_argument("--json", action="store_true")
    adef = asub.add_parser("defaults", help="The project's target, tier and style")
    adef.add_argument("--changes", help="a JSON object; leave out to read")
    adef.add_argument("--json", action="store_true")
    adv = asub.add_parser("derive", help="Record that an asset is a variation of another's version")
    adv.add_argument("id")
    adv.add_argument("--from-asset", required=True)
    adv.add_argument("--from-version", required=True)
    adv.add_argument("--change", default="", help="What should be different")
    adv.add_argument("--copy-notes", action="store_true")
    adv.add_argument("--json", action="store_true")
    ab = asub.add_parser("batch", help="Lists of assets to make with a shared look")
    absub = ab.add_subparsers(dest="batch_cmd", required=True)
    abn = absub.add_parser("new")
    abn.add_argument("--spec", required=True, help="a JSON object: title, items, target, tier, style, palette")
    abs_ = absub.add_parser("show")
    abs_.add_argument("batch_id")
    for p in (abn, abs_, absub.add_parser("list")):
        p.add_argument("--json", action="store_true")
    ash = asub.add_parser("show", help="One asset, or one version's full manifest")
    ash.add_argument("id")
    ash.add_argument("--version")
    ash.add_argument("--json", action="store_true")


def add_delete(asub) -> None:
    ad = asub.add_parser("delete", help="Delete an asset and every version and artifact")
    ad.add_argument("id")
    ad.add_argument("--yes", action="store_true", help="Do not confirm; delete immediately")
    ad.add_argument("--json", action="store_true", help="Print the result as JSON")


def _meant(lib, cmd: str, args):
    """What an asset is for: its own details, the project's defaults, variations and batches."""
    if cmd == "set":
        return lib.update(args.id, json_object(args.changes))
    if cmd == "defaults":
        return lib.defaults(json_object(args.changes) if args.changes else None)
    if cmd == "derive":
        source = lib.get(args.from_asset)
        lib.get_version(args.from_asset, args.from_version)
        record = lib.update(
            args.id,
            {
                **{k: source[k] for k in ("kind", "target", "tier", "style", "tags") if source.get(k)},
                "derived_from": {"asset": args.from_asset, "version": args.from_version, "change": args.change[:4000]},
            },
        )
        reference = outputs.reference_of(lib, args.from_asset)
        if reference:
            outputs.set_reference(lib, args.id, reference)
        notes.seed(lib, args.id, args.from_asset if args.copy_notes else None, args.change)
        return record
    if args.batch_cmd == "new":
        return batch.create(lib, json_object(args.spec))
    if args.batch_cmd == "show":
        return batch.show(lib, args.batch_id)
    return batch.listing(lib)


def run(args: argparse.Namespace, lib: Library) -> int:
    cmd = args.asset_cmd
    if cmd == "new":
        rec = lib.create(args.name, args.category, args.engine, args.brief)
        emit(rec, args.json, f"Created {rec['id']} in {lib.asset_dir(rec['id'])}")
        return 0
    if cmd in ("set", "defaults", "derive", "batch"):
        try:
            data = _meant(lib, cmd, args)
        except (AssetNotFound, ValueError, OSError) as e:
            emit({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
            return 1
        emit(data, args.json, json.dumps(data, indent=2))
        return 0
    if cmd == "list":
        data = [
            {**lib.summary(a["id"]), **publishing(lib, a["id"]), "open_notes": notes.open_count(lib, a["id"])}
            for a in lib.list()
        ]
        emit(
            {"library": str(lib.root), "publish_to": publish_to(lib), "assets": data},
            args.json,
            "\n".join(
                f"{a['id']:<32} {a['category']:<10} {(a['latest_version'] or {}).get('level', 'draft'):<16} {a['name']}"
                for a in data
            )
            or f"No assets in {lib.root}",
        )
        return 0
    if cmd == "show":
        if args.version:
            v = lib.get_version(args.id, args.version)
            v["dir"] = str(lib.version_dir(args.id, args.version))
            v["interrupted"] = lib.interrupted(args.id, args.version)
            emit(v, args.json, json.dumps(v, indent=2))
        else:
            s = lib.summary(args.id)
            s["versions_detail"] = []
            for ver in s["versions"]:
                try:
                    v = lib.get_version(args.id, ver)
                    entry = {
                        k: v.get(k)
                        for k in (
                            "version",
                            "parent",
                            "pipeline",
                            "status",
                            "level",
                            "created_at",
                            "ended_at",
                            "error",
                            "exported",
                        )
                    }
                    entry["interrupted"] = lib.interrupted(args.id, ver)
                    entry["thumbnail"] = v["artifacts"].get("preview:png")
                    s["versions_detail"].append(entry)
                except KeyError:
                    pass
            s["dir"] = str(lib.asset_dir(args.id))
            s.update(publishing(lib, args.id), publish_to=publish_to(lib))
            emit(s, args.json, json.dumps(s, indent=2))
        return 0
    if cmd == "delete":
        try:
            asset = lib.get(args.id)
        except AssetNotFound:
            emit({"ok": False, "error": f"asset {args.id!r} not found"}, args.json, f"✗ asset {args.id!r} not found")
            return 1
        if not args.yes and not sys.stdin.isatty():
            emit(
                {"ok": False, "error": f"refusing to delete {args.id} without --yes"},
                args.json,
                f"✗ refusing to delete {args.id} without --yes",
            )
            return 1
        if not args.yes:
            n = len(asset.get("versions", []))
            ans = input(f"Delete asset {args.id} ({asset['name']}) and all {n} version(s)? (yes/no): ")
            if ans.strip().lower() != "yes":
                print("Cancelled.", file=sys.stderr)
                return 1
        lib.delete(args.id)
        emit({"ok": True, "id": args.id}, args.json, f"Deleted {args.id}")
        return 0
    return 1
