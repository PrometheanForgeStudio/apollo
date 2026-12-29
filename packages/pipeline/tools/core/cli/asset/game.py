"""Getting a version into a game: export, publish, the project's engine, Roblox and disclosure."""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from tools.core import engines, locate, publish, roblox
from tools.core.assets import Library
from tools.core.cli.asset.disclosure import write_report
from tools.core.cli.asset.exports import exported
from tools.core.cli.output import emit
from tools.core.storage import read_json, write_json

COMMANDS = ("export", "assets-dir", "engine", "unreal-engines", "publish", "roblox", "disclosure")


NOT_EXPORTED = "No exported version found: run the pipeline to the package stage first"


def add(asub) -> None:
    ae = asub.add_parser("export", help="Copy a version's package into a folder (e.g. your game's assets folder)")
    ae.add_argument("id")
    ae.add_argument("--version", help="Default: latest exported version")
    ae.add_argument("--to", required=True, help="Destination folder")
    ae.add_argument("--json", action="store_true")
    adir = asub.add_parser("assets-dir", help="Where the project folder's finished assets go")
    adir.add_argument("--set", help="A folder inside the project, such as assets")
    adir.add_argument("--json", action="store_true")
    aen = asub.add_parser("engine", help="Detect the project folder's game engine and record it")
    aen.add_argument("--json", action="store_true")
    aue = asub.add_parser("unreal-engines", help="The installed Unreal Engine versions")
    aue.add_argument("--json", action="store_true")
    apu = asub.add_parser("publish", help="Publish a version's package to the game of its project folder")
    apu.add_argument("id")
    apu.add_argument("--version", help="Default: latest exported version")
    apu.add_argument("--json", action="store_true")
    ax = asub.add_parser("roblox", help="Write a Roblox-ready copy of a packaged version into a folder")
    ax.add_argument("id")
    ax.add_argument("--version", help="Default: latest exported version")
    ax.add_argument("--to", required=True, help="Destination folder; a new folder is made inside it")
    ax.add_argument("--kind", choices=roblox.KINDS, help="Default: character if it has a skeleton, else prop")
    ax.add_argument("--height-studs", type=float, help="Make it this tall (default: metres become studs)")
    ax.add_argument("--longest-studs", type=float, help="Make its longest side this long (things lying down)")
    ax.add_argument("--json", action="store_true")
    ad = asub.add_parser("disclosure", help="Steam AI-content disclosure report for one asset")
    ad.add_argument("id")
    ad.add_argument("--version", help="Default: every exported version")
    ad.add_argument("--to", required=True, help="Write report.json and report.md here")
    ad.add_argument(
        "--format", choices=("json", "md", "both"), default="both", help="Which report(s) to write (default: both)"
    )
    ad.add_argument("--json", action="store_true", help="Also print the report as JSON")


def run(args: argparse.Namespace, lib: Library) -> int:
    cmd = args.asset_cmd
    if cmd == "disclosure":
        return write_report(args, lib)
    if cmd == "export":
        version, src = exported(lib, args.id, args.version)
        if not src:
            print(NOT_EXPORTED, file=sys.stderr)
            return 1
        dest = Path(args.to).expanduser()
        dest.mkdir(parents=True, exist_ok=True)
        copied = []
        for pkg in src.iterdir():
            target = dest / pkg.name
            if target.exists():
                print(f"{target} already exists: not overwritten (remove it or choose another folder)", file=sys.stderr)
                return 1
            shutil.copytree(pkg, target)
            copied.append(str(target))
        emit({"version": version, "copied": copied}, args.json, f"Copied {version} to " + ", ".join(copied))
        return 0
    if cmd == "assets-dir":
        folder = publish.project_folder(lib.root)
        try:
            if not folder:
                raise publish.PublishError("This library isn't inside a project folder")
            marker = folder / "apollo" / "project.json"
            value = publish.assets_dir(folder) if args.set is None else publish.check_assets_dir(folder, args.set)
            # Written down, so what a person sees is what a run will use.
            write_json(marker, {**read_json(marker), "assets_dir": value})
        except publish.PublishError as e:
            emit({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
            return 1
        emit({"assets_dir": value}, args.json, value)
        return 0
    if cmd == "unreal-engines":
        from tools.core.providers.unreal import engines as installed

        versions = [version for version, _ in installed()]
        emit({"engines": versions}, args.json, "\n".join(versions) or "None found")
        return 0
    if cmd == "engine":
        folder = publish.project_folder(lib.root)
        if not folder:
            error = "This library isn't inside a project folder"
            emit({"ok": False, "error": error}, args.json, f"✗ {error}")
            return 1
        marker = folder / "apollo" / "project.json"
        found = engines.detect(folder)
        data = read_json(marker)
        if data.get("engine") != found:
            write_json(marker, {**data, "engine": found})
        program = None
        if found and found["id"] == "godot":
            from tools.core.providers.godot import godot_exe

            program = godot_exe()
        elif found and found["id"] == "unreal":
            from tools.core.providers.unreal import editor

            program = editor(found["version"], commandlet=False)
        elif found and found["id"] == "unity":
            from tools.core.providers.unity import editor as unity_editor

            program = unity_editor(found["version"])
        elif found and found["id"] in engines.PROGRAMS:
            program = locate.find(*engines.PROGRAMS[found["id"]])
        emit(
            {"engine": found, "program": program},
            args.json,
            f"{found['id']} {found['version'] or ''}".strip() if found else "No engine project found",
        )
        return 0
    if cmd == "publish":
        version, src = exported(lib, args.id, args.version)
        try:
            found = src and publish.publish(lib.root, lib.get(args.id), version)
        except (publish.PublishError, OSError) as e:
            emit({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
            return 1
        if not found:
            error = NOT_EXPORTED if not src else "This library isn't inside a project folder"
            emit({"ok": False, "error": error}, args.json, f"✗ {error}")
            return 1
        emit(found, args.json, f"Published {version} to {found['folder']}")
        return 0
    if cmd == "roblox":
        version, src = exported(lib, args.id, args.version)
        if not src:
            print(NOT_EXPORTED, file=sys.stderr)
            return 1
        package = next(p for p in src.iterdir() if p.is_dir())
        try:
            report = roblox.export_package(
                package,
                Path(args.to).expanduser() / f"{package.name}-{version}-roblox",
                kind=args.kind,
                height_studs=args.height_studs,
                longest_studs=args.longest_studs,
            )
        except roblox.RobloxError as e:
            emit({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
            return 1
        lines = [f"Roblox copy of {version} in {report['folder']}"]
        for model in report["models"]:
            size = " x ".join(f"{v:g}" for v in model["size_studs"] or [])
            lines.append(f"{model['name']}: {model['triangles']:,} triangles, {size} studs")
            lines += [f"  {c['level']}: {c['text']}" for c in model["checks"]]
        emit({"version": version, **report}, args.json, "\n".join(lines))
        return 0
    return 1
