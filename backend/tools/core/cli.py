"""CLI domains for the studio core: `hardware`, `provider`, `pipeline`, `asset`.

Read commands take --json and print one JSON document (the web app reads these). `asset run`
is long: the web app starts it as a job, and its log is the run's progress.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path


def add_parsers(subparsers) -> None:
    hw = subparsers.add_parser("hardware", help="What this machine is: OS, CPU, memory, GPUs, disk")
    hw.add_argument("--json", action="store_true")

    prov = subparsers.add_parser("provider", help="Tools and models Apollo can use, and whether they run here")
    psub = prov.add_subparsers(dest="provider_cmd", required=True)
    pl = psub.add_parser("list", help="Every provider, its status and its fit for this machine")
    pl.add_argument("--json", action="store_true")
    pl.add_argument("--capability", help="Only providers offering this capability")
    pc = psub.add_parser("check", help="Details for one provider")
    pc.add_argument("id")
    pc.add_argument("--json", action="store_true")
    pi = psub.add_parser("install", help="Install a provider that is missing (e.g. pipx install)")
    pi.add_argument("id")
    pi.add_argument("--json", action="store_true")

    pipe = subparsers.add_parser("pipeline", help="Asset pipelines")
    pisub = pipe.add_subparsers(dest="pipeline_cmd", required=True)
    pil = pisub.add_parser("list", help="Every pipeline and its parameters")
    pil.add_argument("--json", action="store_true")
    pip = pisub.add_parser("plan", help="Resolve a pipeline's stages and providers without running it")
    pip.add_argument("pipeline")
    pip.add_argument("--param", action="append", default=[], help="name=value (repeat)")
    pip.add_argument("--json", action="store_true")

    asset = subparsers.add_parser("asset", help="The asset library: create, run pipelines, inspect, export")
    asub = asset.add_subparsers(dest="asset_cmd", required=True)
    an = asub.add_parser("new", help="Create an asset")
    an.add_argument("name")
    an.add_argument("--category", default="prop")
    an.add_argument("--engine", default="godot", choices=("godot", "unreal", "generic"))
    an.add_argument("--brief", default="")
    an.add_argument("--json", action="store_true")
    al = asub.add_parser("list", help="Every asset with its latest version")
    al.add_argument("--json", action="store_true")
    ash = asub.add_parser("show", help="One asset, or one version's full manifest")
    ash.add_argument("id")
    ash.add_argument("--version")
    ash.add_argument("--json", action="store_true")
    ar = asub.add_parser("run", help="Run a pipeline as a new version of the asset")
    ar.add_argument("id")
    ar.add_argument("--pipeline", default="prop-3d")
    ar.add_argument("--param", action="append", default=[], help="name=value (repeat)")
    ar.add_argument("--from-version", help="Start from this version's params (a revision); --param overrides")
    ar.add_argument("--allow-remote", action="store_true", help="Allow remote providers for this run (may upload data, may cost)")
    ars = asub.add_parser("resume", help="Continue a failed or cancelled version from where it stopped")
    ars.add_argument("id")
    ars.add_argument("version")
    ars.add_argument("--allow-remote", action="store_true")
    ae = asub.add_parser("export", help="Copy a version's package into a folder (e.g. your game's assets folder)")
    ae.add_argument("id")
    ae.add_argument("--version", help="Default: latest exported version")
    ae.add_argument("--to", required=True, help="Destination folder")
    ae.add_argument("--json", action="store_true")
    ad = asub.add_parser("disclosure", help="Steam AI-content disclosure report for one asset")
    ad.add_argument("id")
    ad.add_argument("--version", help="Default: every exported version")
    ad.add_argument("--to", required=True, help="Write report.json and report.md here")
    ad.add_argument("--format", choices=("json", "md", "both"), default="both",
                    help="Which report(s) to write (default: both)")
    ad.add_argument("--json", action="store_true", help="Also print the report as JSON")


def _disclosure(args, lib) -> int:
    from tools.core.disclosure import asset_disclosure, disclosure_markdown

    version = args.version
    report = asset_disclosure(args.id, version, lib)
    dest = Path(args.to).expanduser()
    dest.mkdir(parents=True, exist_ok=True)

    fmt = args.format
    wrote: list[str] = []
    if fmt in ("json", "both"):
        jp = dest / "report.json"
        jp.write_text(json.dumps(report, indent=2) + "\n")
        wrote.append(str(jp))
    if fmt in ("md", "both"):
        # disclosure_markdown expects a library-shaped report; wrap the single-asset one.
        library_report = {
            "release": {
                "assets": 1 if report["exported_versions"] else 0,
                "assets_with_generative_ai": report["summary"]["any_generative_ai"],
                "assets_with_blocked_licence": report["summary"]["any_blocked_licence"],
                "steam_ai_disclosure_required": report["summary"]["steam_ai_disclosure_required"],
            },
            "assets": [report],
        }
        mp = dest / "report.md"
        mp.write_text(disclosure_markdown(library_report) + "\n")
        wrote.append(str(mp))

    if args.json:
        _print(report, True, "")
    else:
        sm = report["summary"]
        print(f"{args.id}: {len(report['exported_versions'])} exported version(s); "
              f"generative AI: {'yes' if sm['any_generative_ai'] else 'no'}; "
              f"blocked licence: {'yes' if sm['any_blocked_licence'] else 'no'}")
        for w in wrote:
            print(f"Wrote {w}")
    return 0


def _params(pairs: list[str]) -> dict:
    out: dict = {}
    for pair in pairs:
        if "=" not in pair:
            raise ValueError(f"expected name=value, got {pair!r}")
        name, value = pair.split("=", 1)
        try:
            value = json.loads(value)
        except ValueError:
            pass
        out[name] = value
    return out


def _print(data, as_json: bool, text: str) -> None:
    print(json.dumps(data, indent=2, default=str) if as_json else text)


def handle(args: argparse.Namespace) -> int:
    from tools.core.hardware import probe
    from tools.core.licensing import BLOCKING
    from tools.core.providers import default_registry
    registry = default_registry()

    if args.domain == "hardware":
        hw = probe()
        _print(hw, args.json, str(hw))
        return 0
    if args.domain == "provider":
        reg = registry
        if args.provider_cmd == "list":
            hw = probe()
            data = [p.describe(hw) for p in reg.all()]
            if args.capability:
                data = [d for d in data if any(c["id"] == args.capability for c in d["capabilities"])]
            out = {"hardware": hw.to_dict(), "providers": data}
            _print(out, args.json, "\n".join(f"{d['id']:<28} {d['status']['installed'] and 'installed' or 'missing'}" for d in data))
            return 0
        try:
            p = reg.get(args.id)
        except KeyError as e:
            _print({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
            return 1
        if args.provider_cmd == "install":
            import tempfile
            from pathlib import Path as _P
            with tempfile.TemporaryDirectory() as td:
                log = _P(td) / "install.log"
                status = p.install(log)
                tail = log.read_text(errors="replace")[-4000:] if log.exists() else ""
            out = {"ok": status.installed, "installed": status.installed, "provider": p.describe()}
            _print(out, args.json, (tail or f"{p.id}: {'installed' if status.installed else 'install failed'}") .strip())
            return 0 if status.installed else 1
        _print(p.describe(), args.json, json.dumps(p.describe(), indent=2))
        return 0
    if args.domain == "pipeline":
        from tools.core import pipelines
        from tools.core.pipeline import PlanError, plan

        if args.pipeline_cmd == "list":
            data = [p.describe() for p in pipelines.PIPELINES.values()]
            _print(data, args.json, "\n".join(f"{p['id']:<14} {p['title']}: {p['description']}" for p in data))
            return 0
        try:
            _, rows = plan(pipelines.get(args.pipeline), _params(args.param), registry)
        except PlanError as e:
            _print({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
            return 1
        _print({"ok": True, "plan": rows}, args.json,
               "\n".join(f"{r['id']:<14} {r.get('provider', '')}  {r.get('skip_reason', '')}" for r in rows))
        return 0

    from tools.core import pipelines
    from tools.core.assets import Library
    from tools.core.pipeline import run as run_pipeline
    from tools.core.procs import CancelFlag

    lib = Library()
    cmd = args.asset_cmd
    if cmd == "new":
        rec = lib.create(args.name, args.category, args.engine, args.brief)
        _print(rec, args.json, f"Created {rec['id']} in {lib.asset_dir(rec['id'])}")
        return 0
    if cmd == "list":
        data = [lib.summary(a["id"]) for a in lib.list()]
        _print({"library": str(lib.root), "assets": data}, args.json,
               "\n".join(f"{a['id']:<32} {a['category']:<10} {(a['latest_version'] or {}).get('level', 'draft'):<16} {a['name']}" for a in data)
               or f"No assets in {lib.root}")
        return 0
    if cmd == "show":
        if args.version:
            v = lib.get_version(args.id, args.version)
            v["dir"] = str(lib.version_dir(args.id, args.version))
            v["interrupted"] = lib.interrupted(args.id, args.version)
            _print(v, args.json, json.dumps(v, indent=2))
        else:
            s = lib.summary(args.id)
            s["versions_detail"] = []
            for ver in s["versions"]:
                try:
                    v = lib.get_version(args.id, ver)
                    entry = {k: v.get(k) for k in ("version", "parent", "pipeline", "status", "level",
                                                   "created_at", "ended_at", "error", "exported")}
                    entry["interrupted"] = lib.interrupted(args.id, ver)
                    s["versions_detail"].append(entry)
                except KeyError:
                    pass
            s["dir"] = str(lib.asset_dir(args.id))
            _print(s, args.json, json.dumps(s, indent=2))
        return 0
    if cmd in ("run", "resume"):
        cancel = CancelFlag().install()
        if cmd == "run":
            asset = lib.get(args.id)
            params = {}
            parent = None
            if args.from_version:
                parent = args.from_version
                params.update(lib.get_version(args.id, parent)["params"])
            params.setdefault("name", asset["name"])
            params.setdefault("engine", asset.get("engine", "godot"))
            params.update(_params(args.param))
            pipe = pipelines.get(args.pipeline)
            rec = lib.new_version(args.id, pipe.id, params, parent)
            version = rec["version"]
            print(f"{args.id} {version}: {pipe.title}" + (f" (revision of {parent})" if parent else ""), flush=True)
        else:
            version = args.version
            pipe = pipelines.get(lib.get_version(args.id, version)["pipeline"])
        result = run_pipeline(lib, args.id, version, pipe, registry, cancelled=cancel,
                              allow_remote=args.allow_remote, log=lambda m: print(m, flush=True))
        print(f"Manifest: {lib.version_dir(args.id, version) / 'version.json'}")
        return 0 if result["status"] == "completed" else 1
    if cmd == "disclosure":
        return _disclosure(args, lib)
    if cmd == "export":
        asset = lib.get(args.id)
        versions = [args.version] if args.version else list(reversed(asset["versions"]))
        for ver in versions:
            src = lib.asset_dir(args.id) / "exports" / asset.get("engine", "godot") / ver
            if src.is_dir():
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
                _print({"version": ver, "copied": copied}, args.json, f"Copied {ver} to " + ", ".join(copied))
                return 0
        print("No exported version found: run the pipeline to the package stage first", file=sys.stderr)
        return 1
    return 1