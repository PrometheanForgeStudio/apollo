"""A version's files: check, convert, look at and inspect them."""

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

from tools.core import outputs
from tools.core.assets import AssetNotFound, Library
from tools.core.cli.output import emit

COMMANDS = ("check", "convert", "reference", "look", "inspect")


def add(asub) -> None:
    ck = asub.add_parser("check", help="Render or check a version: views, uv, print, fidelity, projection")
    ck.add_argument("--kind", required=True, choices=outputs.CHECKS)
    ck.add_argument("--options", help="JSON: what else the check takes (see outputs.check)")
    ck.add_argument("--process", default="fdm", choices=("fdm", "resin"))
    ck.add_argument("--height-mm", type=float)
    ck.add_argument("--azimuth", type=float, default=0.0, help="projection: where the picture was taken from")
    ck.add_argument("--elevation", type=float, default=0.0)
    look = asub.add_parser("look", help="Part of the reference picture, enlarged, with its colours")
    look.add_argument("id")
    look.add_argument("--box", required=True, help="left,top,right,bottom from 0 to 1")
    look.add_argument("--json", action="store_true")
    ins = asub.add_parser("inspect", help="What is in a model file, without adding it to the library")
    ins.add_argument("file")
    ins.add_argument("--json", action="store_true")
    cv = asub.add_parser("convert", help="Write a version as glb, fbx, usdz, stl or 3mf")
    cv.add_argument("--to", required=True, choices=(*outputs.FORMATS, "bundle"))
    cv.add_argument("--formats", help="For --to bundle: the formats to put in it, with commas")
    cv.add_argument("--options", help="JSON: the fit coupon's shape and sizes")
    cv.add_argument("--finish", help="For glb or usdz: show only this finish")
    for p in (ck, cv):
        p.add_argument("id")
        p.add_argument("version")
        p.add_argument("--json", action="store_true")
    rf = asub.add_parser("reference", help="Keep the picture an asset should look like")
    rf.add_argument("id")
    rf.add_argument("file")
    rf.add_argument("--json", action="store_true")


def run(args: argparse.Namespace, lib: Library) -> int:
    cmd = args.asset_cmd
    if cmd == "look":
        try:
            data = outputs.look_at_reference(lib, args.id, [float(v) for v in args.box.split(",")])
        except (AssetNotFound, ValueError, OSError) as e:
            emit({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
            return 1
        emit(data, args.json, json.dumps(data, indent=2))
        return 0
    if cmd == "inspect":
        with tempfile.TemporaryDirectory() as work:
            try:
                data = outputs.inspect_file(Path(args.file), Path(work))
            except (ValueError, OSError) as e:
                emit({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
                return 1
        emit(data, args.json, json.dumps(data, indent=2))
        return 0
    if cmd in ("check", "convert", "reference"):
        try:
            if cmd == "check":
                data = outputs.check(
                    lib,
                    args.id,
                    args.version,
                    args.kind,
                    args.process,
                    args.height_mm,
                    args.azimuth,
                    args.elevation,
                    json.loads(args.options) if args.options else None,
                )
            elif cmd == "convert":
                options = json.loads(args.options) if args.options else None
                if args.to == "bundle":
                    data = outputs.bundle(lib, args.id, args.version, (args.formats or "").split(","), options)
                else:
                    data = outputs.convert(lib, args.id, args.version, args.to, args.finish, options)
            else:
                data = {"path": str(outputs.set_reference(lib, args.id, Path(args.file)))}
        except (AssetNotFound, ValueError, OSError) as e:
            emit({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
            return 1
        emit(data, args.json, json.dumps(data, indent=2))
        return 0
    return 1
