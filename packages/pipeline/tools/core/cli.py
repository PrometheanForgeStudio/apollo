"""CLI domains for the studio core: `hardware`, `provider`, `pipeline`, `asset`.

Read commands take --json and print one JSON document (the web app reads these). `asset run`
is long: the web app starts it as a job, and its log is the run's progress.
"""

from __future__ import annotations

import argparse
import subprocess
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from tools.core import addons, batch, blender_helpers, build_scripts, engines, market, notes, optin, outputs, polyhaven, publish, roblox
from tools.core.storage import read_json, write_json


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

    comp = subparsers.add_parser("component", help="Models, tools and dependencies: see, install, remove")
    csub = comp.add_subparsers(dest="component_cmd", required=True)
    cl = csub.add_parser("list", help="What is installed, what it costs, and how to get the rest")
    cl.add_argument("--json", action="store_true")
    agree = csub.add_parser("accept", help="Agree to the licence of a model that is off by default")
    agree.add_argument("id")
    agree.add_argument("--country", required=True, help="Two-letter code of the country you are in")
    agree.add_argument("--yes", action="store_true", help="You have read and agree to the terms")
    agree.add_argument("--json", action="store_true")
    revoke = csub.add_parser("revoke", help="Turn such a model off again")
    revoke.add_argument("id")
    revoke.add_argument("--json", action="store_true")
    for verb, what in (("install", "Download and set up one component"), ("remove", "Delete a model Apollo downloaded")):
        action = csub.add_parser(verb, help=what)
        action.add_argument("id")
        action.add_argument("--yes", action="store_true", help="you have agreed to the size, source and licence")
        action.add_argument("--json", action="store_true")

    addon = subparsers.add_parser("addon", help="Add-ons: other people's tools, pinned to a commit")
    asubs = addon.add_subparsers(dest="addon_cmd", required=True)
    asubs.add_parser("list", help="Installed add-ons and their tools").add_argument("--json", action="store_true")
    aa = asubs.add_parser("add", help="Show what installing <git url>@<commit> would do; --yes installs it")
    aa.add_argument("source")
    aa.add_argument("--yes", action="store_true", help="you have read the plan and trust this code")
    aa.add_argument("--json", action="store_true")
    ar = asubs.add_parser("remove", help="Delete an installed add-on")
    ar.add_argument("id")
    ar.add_argument("--json", action="store_true")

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
    mk = subparsers.add_parser("market", help="Models on Sketchfab and Poly Pizza")
    mks = mk.add_subparsers(dest="market_cmd", required=True).add_parser("search", help="Search downloadable models")
    mks.add_argument("--source", default="sketchfab", choices=market.SOURCES)
    mks.add_argument("--query", required=True)
    mks.add_argument("--json", action="store_true")
    bh = subparsers.add_parser("blender-helpers", help="Scripts for working on a model in Blender by hand")
    bh.add_argument("--json", action="store_true")

    pipe = subparsers.add_parser("pipeline", help="Asset pipelines")
    pisub = pipe.add_subparsers(dest="pipeline_cmd", required=True)
    pil = pisub.add_parser("list", help="Every pipeline and its parameters")
    pil.add_argument("--json", action="store_true")
    pip = pisub.add_parser("plan", help="Resolve a pipeline's stages and providers without running it")
    pip.add_argument("pipeline")
    pip.add_argument("--param", action="append", default=[], help="name=value (repeat)")
    pip.add_argument("--json", action="store_true")

    wf = subparsers.add_parser("workflow", help="Pipelines written as a graph (apollo.workflow/1)")
    wfsub = wf.add_subparsers(dest="workflow_cmd", required=True)
    wfc = wfsub.add_parser("check", help="Check a workflow file and resolve its providers without running it")
    wfc.add_argument("file")
    wfc.add_argument("--allow-remote", action="store_true")
    wfc.add_argument("--json", action="store_true")
    wft = wfsub.add_parser("types", help="Every node type, its ports and settings")
    wft.add_argument("--json", action="store_true")
    wfv = wfsub.add_parser("validate", help="Check a workflow file's graph, whatever is installed here")
    wfv.add_argument("file")
    wfv.add_argument("--json", action="store_true")
    wfl = wfsub.add_parser("templates", help="The library of template workflows")
    wfl.add_argument("--json", action="store_true")
    wft = wfsub.add_parser("template", help="Write one template workflow")
    wft.add_argument("template")
    for name in ("category", "kind", "target", "tier"):
        wft.add_argument(f"--{name}", default="", help="Of the asset it is for, for its triangle budget")
    wfe = wfsub.add_parser("export", help="Write the workflow a built-in pipeline builds with these parameters")
    wfe.add_argument("pipeline")
    wfe.add_argument("--param", action="append", default=[], help="name=value (repeat)")
    wfe.add_argument("--out", help="File to write; default: print it")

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

    bl = subparsers.add_parser("blender", help="Run an agent's build script in a background Blender")
    bl.add_argument("asset_id")
    bl.add_argument("code_file", help="The script; a copy is kept in the asset's scripts folder")
    bl.add_argument("--name", default="script")
    bl.add_argument("--start", default="", help="new, or a version; default: go on from the last run")
    bl.add_argument("--no-look", action="store_true", help="Render no pictures")
    bl.add_argument("--json", action="store_true")

    upg = subparsers.add_parser("upgrade", help="Upgrade guidance: check installed tools against the supported minimums")
    usub = upg.add_subparsers(dest="upgrade_cmd", required=True)
    uc = usub.add_parser("check", help="Compare installed tool versions against DEVELOPMENT.md minimums")
    uc.add_argument("--json", action="store_true", help="Print result as JSON")
    bench = subparsers.add_parser("benchmark", help="Benchmark a pipeline run: wall time and peak memory")
    bsub = bench.add_subparsers(dest="benchmark_cmd", required=True)
    br = bsub.add_parser("run", help="Run a pipeline once in a temp library and record wall time + peak RSS")
    br.add_argument("pipeline", default="prop-3d", nargs="?", help="Pipeline id (default: prop-3d)")
    br.add_argument("--param", action="append", default=[], help="name=value (repeat)")
    br.add_argument("--concurrency", type=int, default=1, help="Run N pipelines at once (default: 1)")
    br.add_argument("--json", action="store_true", help="Print result as JSON")
    br.add_argument("--baseline", default="benchmark_baseline.json",
                    help="Baseline file (default: benchmark_baseline.json next to this module)")

    qa = subparsers.add_parser("qa", help="Headless-browser QA: load a page, drive it, capture screenshots + report.json")
    qsub = qa.add_subparsers(dest="qa_cmd", required=True)
    qr = qsub.add_parser("run", help="Run a headless QA check against a served page")
    qr.add_argument("url", help="Page URL to load (e.g. http://127.0.0.1:4851/)")
    qr.add_argument("label", help="Short name for qa/out/<label>/")
    qr.add_argument("--quick", action="store_true", help="Shorter hold times (faster smoke check)")
    qr.add_argument("--json", action="store_true", help="Print the report as JSON")
    asset = subparsers.add_parser("asset", help="The asset library: create, run pipelines, inspect, export")
    asub = asset.add_subparsers(dest="asset_cmd", required=True)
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
    ar = asub.add_parser("run", help="Run a pipeline as a new version of the asset")
    ar.add_argument("id")
    ar.add_argument("--pipeline", help="Default: prop-3d")
    ar.add_argument("--workflow", help="An apollo.workflow/1 file to run instead of a built-in pipeline")
    ar.add_argument("--param", action="append", default=[], help="name=value (repeat)")
    ar.add_argument("--files-under", action="append", metavar="DIR",
                    help="A workflow may only import files inside this folder (repeat)")
    ar.add_argument("--until", metavar="NODE", help="Workflow only: run this node and what feeds it, no more")
    ar.add_argument("--node", help="Workflow only: like --until, and make this node's outputs again")
    ar.add_argument("--no-cache", action="store_true",
                    help="Workflow only: reuse nothing from earlier versions, and draw a new seed")
    ar.add_argument("--from-version", help="Start from this version's params (a revision); --param overrides")
    ar.add_argument("--from-stage", help="With --from-version: keep the stages before this one, run the rest")
    ar.add_argument("--allow-remote", action="store_true", help="Allow remote providers for this run (may upload data, may cost)")
    ar.add_argument("--asked-by", help="Somebody else asks for this run: it waits for a person before anything happens")
    ars = asub.add_parser("resume", help="Continue a failed or cancelled version from where it stopped")
    ars.add_argument("id")
    ars.add_argument("version")
    ars.add_argument("--allow-remote", action="store_true")
    ars.add_argument("--files-under", action="append", metavar="DIR",
                     help="A workflow may only import files inside this folder (repeat)")
    aw = asub.add_parser("workflow", help="The graph a version was made from, to change and run again")
    aw.add_argument("id")
    aw.add_argument("version")
    aw.add_argument("--json", action="store_true")
    af = asub.add_parser("forget", help="Make a workflow node's outputs again next time, without running now")
    af.add_argument("id")
    af.add_argument("stage")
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
    ad.add_argument("--format", choices=("json", "md", "both"), default="both",
                    help="Which report(s) to write (default: both)")
    ad.add_argument("--json", action="store_true", help="Also print the report as JSON")
    ad = asub.add_parser("delete", help="Delete an asset and every version and artifact")
    ad.add_argument("id")
    ad.add_argument("--yes", action="store_true", help="Do not confirm; delete immediately")
    ad.add_argument("--json", action="store_true", help="Print the result as JSON")
    no = asub.add_parser("note", help="Change requests pinned on an asset")
    nsub = no.add_subparsers(dest="note_cmd", required=True)
    nl = nsub.add_parser("list", help="An asset's notes and whether each was acted on")
    na = nsub.add_parser("add", help="Write a note about a version")
    nr = nsub.add_parser("reply", help="Add to a note's thread")
    ns = nsub.add_parser("set", help="Mark a note open, done or declined")
    for p in (nl, na, nr, ns):
        p.add_argument("id")
        p.add_argument("--json", action="store_true")
    na.add_argument("--version", required=True)
    na.add_argument("--text", required=True)
    na.add_argument("--point", help="x,y,z on the model (glTF: y up)")
    na.add_argument("--detail", help="JSON: normal, object, material, camera of the pin")
    na.add_argument("--by", default="")
    nr.add_argument("note")
    nr.add_argument("--text", required=True)
    nr.add_argument("--by", default="")
    ns.add_argument("note")
    ns.add_argument("status", choices=("open", "done", "declined"))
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
    ns_ = nsub.add_parser("shot", help="Keep the screenshot a note was written from")
    ns_.add_argument("id")
    ns_.add_argument("note")
    ns_.add_argument("file")
    ns_.add_argument("--closeup", action="store_true", help="The close-up of the pin")
    ns_.add_argument("--json", action="store_true")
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


def _component(args: argparse.Namespace) -> int:
    from dataclasses import asdict

    from tools.core import components

    if args.component_cmd == "list":
        rows = [asdict(c) for c in components.catalog()]
        _print(rows, args.json, "\n".join(f"{r['id']:<20} {'installed' if r['installed'] else 'missing'}" for r in rows))
        return 0
    if args.component_cmd == "revoke":
        optin.revoke(args.id)
        _print({"ok": True, "component": asdict(components.get(args.id))}, args.json, f"{args.id}: off")
        return 0
    if args.component_cmd == "accept":
        terms = components.warnings().get(args.id)
        if terms is None:
            _print({"ok": False, "error": f"{args.id} has no licence to approve"}, args.json,
                   f"✗ {args.id} has no licence to approve")
            return 1
        if not args.yes:
            print(f"{terms.terms}\n  licence: {terms.licence_url}")
            if not sys.stdin.isatty() or input(f"Are you in {args.country.upper()}, and do you agree? [y/N] ").strip().lower() != "y":
                print("not done; pass --yes once you agree")
                return 1
        try:
            optin.accept(args.id, args.country, terms)
        except ValueError as e:
            _print({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
            return 1
        _print({"ok": True, "component": asdict(components.get(args.id))}, args.json, f"{args.id}: agreed; it can be installed")
        return 0
    c = components.get(args.id)
    if not args.yes:
        size = f", {c.size_gb:g} GB" if c.size_gb and args.component_cmd == "install" else ""
        print(f"{args.component_cmd} {c.name}{size}\n  source: {c.source}\n  licence: {c.licence or 'its own'}")
        if c.command and args.component_cmd == "install":
            print(f"  runs: {c.command}")
        if not sys.stdin.isatty() or input("Continue? [y/N] ").strip().lower() != "y":
            print("not done; pass --yes once you agree")
            return 1
    done = (components.install if args.component_cmd == "install" else components.remove)(args.id)
    _print({"ok": True, "component": asdict(done)}, args.json,
           f"{done.id}: {'installed' if done.installed else 'removed' if args.component_cmd == 'remove' else 'not installed'}")
    return 0 if args.component_cmd == "remove" or done.installed else 1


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


def _load_packs() -> None:
    from tools.core import publish, workflow
    from tools.core.assets import Library

    workflow.load_packs(publish.project_folder(Library().root))


def _nodes(args: argparse.Namespace) -> int:
    from tools.core import nodes

    if args.nodes_cmd == "list":
        rows = [nodes.describe(p) for p in nodes.PACKS.values()]
        _print({"ok": True, "packs": rows}, args.json, "\n".join(
            f"{r['name']:<20} {'approved' if r['approved'] else 'not approved'}  {r['hash']}  {r['problem']}"
            for r in rows) or "No node packs.")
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
        _print({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
        return 1
    _print({"ok": True, "pack": nodes.describe(pack)}, args.json,
           f"{pack.name}: {'approved' if args.nodes_cmd == 'approve' else 'not approved'}")
    return 0


def handle(args: argparse.Namespace) -> int:
    if args.domain in ("asset", "workflow", "nodes"):
        _load_packs()
    if args.domain == "nodes":
        return _nodes(args)
    try:
        return _handle(args)
    except (KeyError, ValueError, RuntimeError, NotImplementedError, OSError) as e:
        # Expected refusals (no such asset, bad value) answer in the caller's format, not a traceback.
        message = str(e.args[0]) if isinstance(e, KeyError) and e.args else str(e)
        if type(e).__name__ == "AssetNotFound":
            message = f"not found: {message}"
        _print({"ok": False, "error": message}, getattr(args, "json", False), f"✗ {message}")
        return 1


def _handle(args: argparse.Namespace) -> int:
    from tools.core.hardware import probe
    from tools.core.licensing import BLOCKING
    from tools.core.providers import default_registry
    registry = default_registry()

    if args.domain == "hardware":
        hw = probe()
        _print(hw, args.json, str(hw))
        return 0
    if args.domain == "component":
        return _component(args)
    if args.domain == "addon":
        try:
            if args.addon_cmd == "add":
                done = addons.add(args.source, confirm=args.yes)
                plan = done["plan"]
                said = (f"installed {plan['id']}" if done["installed"] else
                        f"{plan['name']} {plan['version']} by {plan['author']}, {plan['licence']}\n"
                        f"setup: {' '.join(plan['setup']) or 'none'}\n{plan['warning']}\nRun again with --yes to install.")
                _print({"ok": True, **done}, args.json, said)
            elif args.addon_cmd == "remove":
                addons.remove(args.id)
                _print({"ok": True, "removed": args.id}, args.json, f"removed {args.id}")
            else:
                found = addons.installed()
                _print(found, args.json, "\n".join(f"{a['id']}: {a['name']} {a['version']} ({a['tier']})" for a in found)
                       or "no add-on installed")
        except (ValueError, OSError, subprocess.SubprocessError) as e:
            _print({"ok": False, "error": str(e)}, args.json, f"error: {e}")
            return 1
        return 0
    if args.domain == "polyhaven" and args.polyhaven_cmd == "fetch":
        from tools.core.assets import AssetNotFound, Library
        try:
            library = Library()
            library.get(args.asset)
            into = library.asset_dir(args.asset) / "scripts" / "polyhaven" / args.resolution
            got = polyhaven.fetch(args.id, args.resolution, into)
        except (OSError, ValueError, AssetNotFound) as e:
            _print({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
            return 1
        _print(got, args.json, "\n".join(got["paths"].values()))
        return 0
    if args.domain == "polyhaven":
        try:
            results = polyhaven.search(args.query, args.type)
        except (OSError, ValueError) as e:
            _print({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
            return 1
        _print({"results": results}, args.json, "\n".join(f"{r['id']:<32} {r['name']}" for r in results) or "Nothing.")
        return 0
    if args.domain == "market":
        try:
            results = market.search(args.source, args.query)
        except (OSError, ValueError) as e:
            _print({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
            return 1
        _print({"results": results}, args.json,
               "\n".join(f"{r['id']:<34} {r['licence']:<14} {r['name']}" for r in results) or "Nothing.")
        return 0
    if args.domain == "blender-helpers":
        found = blender_helpers.catalog()
        _print(found, args.json, "\n".join(f"{h['script']:34} {h['mode']:9} {h['does']}" for h in found["helpers"]))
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
        from tools.core.assets import Library
        from tools.core.pipeline import PlanError, plan
        from tools.core.progress import add_usual

        if args.pipeline_cmd == "list":
            data = [p.describe() for p in pipelines.PIPELINES.values()]
            _print(data, args.json, "\n".join(f"{p['id']:<14} {p['title']}: {p['description']}" for p in data))
            return 0
        try:
            _, rows = plan(pipelines.get(args.pipeline), _params(args.param), registry)
        except PlanError as e:
            _print({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
            return 1
        add_usual(rows, Library().root)
        _print({"ok": True, "plan": rows}, args.json,
               "\n".join(f"{r['id']:<14} {r.get('provider', '')}  {r.get('skip_reason', '')}" for r in rows))
        return 0

    if args.domain == "workflow":
        from tools.core import pipelines, workflow, workflow_library
        from tools.core.pipeline import PlanError, plan

        if args.workflow_cmd == "types":
            types = workflow.node_types()
            _print({"ok": True, "types": types}, args.json, "\n".join(types))
            return 0
        if args.workflow_cmd == "templates":
            found = workflow_library.listing()
            _print({"ok": True, "templates": found}, args.json,
                   "\n".join(f"{t['id']:<24} {t['title']}" for t in found))
            return 0
        if args.workflow_cmd == "template":
            try:
                data = workflow_library.build(
                    args.template, {"category": args.category, "kind": args.kind,
                                    "target": args.target, "tier": args.tier})
            except (PlanError, ValueError) as e:
                print(f"✗ {e}", file=sys.stderr)
                return 1
            print(json.dumps(data, indent=2))
            return 0
        if args.workflow_cmd == "validate":
            problem = None
            try:
                workflow.compile_workflow(read_json(Path(args.file)))
            except (PlanError, ValueError, OSError) as e:
                problem = str(e)
            _print({"ok": True, "problem": problem}, args.json, problem or "valid")
            return 0
        try:
            if args.workflow_cmd == "export":
                data = workflow.export(pipelines.get(args.pipeline), _params(args.param))
                if args.out:
                    write_json(Path(args.out), data)
                    print(f"Wrote {args.out}")
                else:
                    print(json.dumps(data, indent=2))
                return 0
            pipe = workflow.compile_workflow(read_json(Path(args.file)))
            graph = read_json(Path(args.file))
            _, rows = plan(pipe, workflow.placeholders(graph), registry, allow_remote=args.allow_remote)
        except (PlanError, KeyError, ValueError, OSError) as e:
            error = str(e.args[0]) if isinstance(e, KeyError) and e.args else str(e)
            if args.workflow_cmd == "export":
                print(f"✗ {error}", file=sys.stderr)
            else:
                _print({"ok": False, "error": error}, args.json, f"✗ {error}")
            return 1
        inputs = graph.get("inputs") or {}
        _print({"ok": True, "pipeline": pipe.id, "inputs": inputs, "plan": rows}, args.json,
               "\n".join([f"input {k:<8} {'default ' + str(v['default']) if 'default' in v else 'required'}"
                          for k, v in inputs.items()]
                         + [f"{r['id']:<14} {r.get('provider', '')}  {r.get('skip_reason', '')}" for r in rows]))
        return 0

    if args.domain == "benchmark":
        return _benchmark(args)
    if args.domain == "blender":
        from tools.core.assets import AssetNotFound, Library
        try:
            data = build_scripts.run(Library(), args.asset_id, args.name,
                                     Path(args.code_file).read_text(encoding="utf-8"), args.start, not args.no_look)
        except AssetNotFound:
            _print({"ok": False, "error": f"no asset or version {args.asset_id} {args.start}"}, args.json, "✗ not found")
            return 1
        except (ValueError, OSError, RuntimeError) as e:     # RuntimeError: another run holds the lock
            _print({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
            return 1
        _print(data, args.json, json.dumps(data))
        return 0

    if args.domain == "upgrade":
        return _upgrade(args)
    if args.domain == "qa":
        return _qa(args)

    from tools.core import pipelines, rerun, stage_cache, workflow
    from tools.core.approvals import APPROVED, PENDING, REJECTED, pending_approvals, set_approval
    from tools.core.assets import AssetNotFound, Library
    from tools.core.pipeline import PlanError, run as run_pipeline
    from tools.core.procs import CancelFlag

    lib = Library()
    cmd = args.asset_cmd
    if cmd == "new":
        rec = lib.create(args.name, args.category, args.engine, args.brief)
        _print(rec, args.json, f"Created {rec['id']} in {lib.asset_dir(rec['id'])}")
        return 0
    if cmd in ("set", "defaults", "derive", "batch"):
        try:
            data = _meant(lib, cmd, args)
        except (AssetNotFound, ValueError, OSError) as e:
            _print({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
            return 1
        _print(data, args.json, json.dumps(data, indent=2))
        return 0
    if cmd == "list":
        data = [{**lib.summary(a["id"]), **_publishing(lib, a["id"]), "open_notes": notes.open_count(lib, a["id"])}
                for a in lib.list()]
        _print({"library": str(lib.root), "publish_to": _publish_to(lib), "assets": data}, args.json,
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
                    entry["thumbnail"] = v["artifacts"].get("preview:png")
                    s["versions_detail"].append(entry)
                except KeyError:
                    pass
            s["dir"] = str(lib.asset_dir(args.id))
            s.update(_publishing(lib, args.id), publish_to=_publish_to(lib))
            _print(s, args.json, json.dumps(s, indent=2))
        return 0
    if cmd == "workflow":
        try:
            record = lib.get_version(args.id, args.version)
            graph = workflow.editable(record, lib.version_dir(args.id, args.version))
        except (AssetNotFound, PlanError, KeyError, ValueError, OSError) as e:
            print(f"✗ {e}", file=sys.stderr)
            return 1
        _print({"ok": True, "workflow": graph}, args.json, json.dumps(graph, indent=2))
        return 0
    if cmd == "forget":
        count = workflow.forget(lib, args.id, args.stage)
        _print({"ok": True, "versions": count}, False, f"{args.stage}: {count} version(s) will not be reused")
        return 0
    if cmd in ("run", "resume"):
        cancel = CancelFlag().install()
        if cmd == "run":
            asset = lib.get(args.id)
            parent = args.from_version
            # Choices carry over to a revision; a one-off order (a spot fix, a skin) does not.
            before = lib.get_version(args.id, parent) if parent else {}
            carried = before.get("params", {})
            given = _params(args.param)
            meant = lib.defaults() | {k: v for k, v in asset.items() if v}
            if args.from_stage and not parent:
                print("✗ --from-stage needs --from-version", file=sys.stderr)
                return 1
            graph = None
            try:
                if args.workflow:
                    if args.pipeline:
                        raise ValueError("give --pipeline or --workflow, not both")
                    graph = read_json(Path(args.workflow))
                elif (args.pipeline or "").startswith(workflow.PREFIX):
                    # A version keeps its workflow, so it can run again without the file.
                    if before.get("pipeline") != args.pipeline:
                        raise ValueError(f"{args.pipeline}: give --workflow, or --from-version of a version it made")
                    graph = before["workflow"]
                if graph is None:
                    if args.until or args.node or args.no_cache:
                        raise ValueError("--until, --node and --no-cache are for workflows")
                    name = args.pipeline or "prop-3d"
                    params = pipelines.run_params(name, carried, given, meant, same_build=bool(args.from_stage))
                    params.setdefault("name", asset["name"])
                    params.setdefault("engine", asset.get("engine", "godot"))
                    pipe = pipelines.get(name)
                else:
                    if args.until and args.node:
                        raise ValueError("give --until or --node, not both")
                    until = args.until or args.node
                    pipe = workflow.compile_workflow(graph, until)
                    # What another pipeline was told (a provider for its stage) is not this graph's.
                    same = carried if before.get("pipeline") == pipe.id else {}
                    params = workflow.run_params(graph, same, given, meant)
                    if args.no_cache:
                        if "seed" not in given:
                            params.pop("seed", None)
                    elif params.get("seed") is None:
                        seed = workflow.last_seed(lib, args.id, pipe.id)
                        if seed is not None:
                            params["seed"] = seed
                    pipe.build(dict(params))    # a missing input is said before a version is made
            except (PlanError, ValueError, OSError) as e:
                print(f"✗ {e}", file=sys.stderr)
                return 1
            # What a change or a finish was made from; its parameters are not carried over.
            parent = parent or params.get("change_version")
            if args.from_stage:
                try:
                    kept = rerun.kept_stages(lib, args.id, args.from_version, args.from_stage, pipe, params, registry)
                except (ValueError, OSError) as e:
                    print(f"✗ {e}", file=sys.stderr)
                    return 1
            if graph and args.files_under:
                done = kept if args.from_stage else []
                try:
                    workflow.refuse_files([s for s in pipe.build(dict(params)) if s.id not in done], args.files_under)
                except PlanError as e:
                    print(f"✗ {e}", file=sys.stderr)
                    return 1
            rec = lib.new_version(args.id, pipe.id, params, parent)
            version = rec["version"]
            if graph:
                rec["workflow"] = graph
                if until:
                    rec["until"] = until
                # A stage asked for again is really run again.
                fresh = workflow.node_stages(graph, args.node) if args.node else []
                if args.from_stage:
                    fresh += [s.id for s in pipe.build(dict(params)) if s.id not in kept]
                if args.no_cache:
                    fresh = [stage_cache.ALL]
                if fresh:
                    rec["fresh"] = fresh
                lib.save_version(rec)
            if args.from_stage:
                rerun.keep(lib, args.id, args.from_version, rec, kept)
            if args.asked_by:
                rec["requested_by"] = args.asked_by[:80]
                lib.save_version(rec)
            job = os.environ.get("STUDIO_JOB_DIR")
            if job and Path(job).is_dir():  # what the Studio resumes if this job is interrupted
                Path(job, "version").write_text(version, "utf-8")
            print(f"{args.id} {version}: {pipe.title}" + (f" (revision of {parent})" if parent else ""), flush=True)
        else:
            version = args.version
            record = lib.get_version(args.id, version)
            pipe = workflow.pipeline_of(record)
            if record.get("workflow") and args.files_under:
                left = [s for s in pipe.build(dict(record["params"]))
                        if record["stages"].get(s.id, {}).get("status") not in ("completed", "awaiting-approval")]
                try:
                    workflow.refuse_files(left, args.files_under)
                except PlanError as e:
                    print(f"✗ {e}", file=sys.stderr)
                    return 1
        result = run_pipeline(lib, args.id, version, pipe, registry, cancelled=cancel,
                              allow_remote=args.allow_remote, log=lambda m: print(m, flush=True))
        if not result.get("workflow"):
            try:
                result["graph"] = workflow.graph_of(result, lib.asset_dir(result["asset_id"]))
                lib.save_version(result)
            except (PlanError, KeyError, ValueError, OSError) as e:
                print(f"No workflow kept with {version}: {e}", file=sys.stderr)
        print(f"Manifest: {lib.version_dir(args.id, version) / 'version.json'}")
        return 0 if result["status"] in ("completed", "awaiting-approval") else 1
    if cmd == "delete":
        try:
            asset = lib.get(args.id)
        except AssetNotFound:
            _print({"ok": False, "error": f"asset {args.id!r} not found"}, args.json,
                   f"✗ asset {args.id!r} not found")
            return 1
        if not args.yes and not sys.stdin.isatty():
            _print({"ok": False, "error": f"refusing to delete {args.id} without --yes"}, args.json,
                   f"✗ refusing to delete {args.id} without --yes")
            return 1
        if not args.yes:
            n = len(asset.get("versions", []))
            ans = input(f"Delete asset {args.id} ({asset['name']}) and all {n} version(s)? (yes/no): ")
            if ans.strip().lower() != "yes":
                print("Cancelled.", file=sys.stderr)
                return 1
        lib.delete(args.id)
        _print({"ok": True, "id": args.id}, args.json, f"Deleted {args.id}")
        return 0
    if cmd == "look":
        try:
            data = outputs.look_at_reference(lib, args.id, [float(v) for v in args.box.split(",")])
        except (AssetNotFound, ValueError, OSError) as e:
            _print({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
            return 1
        _print(data, args.json, json.dumps(data, indent=2))
        return 0
    if cmd == "inspect":
        with tempfile.TemporaryDirectory() as work:
            try:
                data = outputs.inspect_file(Path(args.file), Path(work))
            except (ValueError, OSError) as e:
                _print({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
                return 1
        _print(data, args.json, json.dumps(data, indent=2))
        return 0
    if cmd in ("check", "convert", "reference"):
        try:
            if cmd == "check":
                data = outputs.check(lib, args.id, args.version, args.kind, args.process, args.height_mm,
                                     args.azimuth, args.elevation, json.loads(args.options) if args.options else None)
            elif cmd == "convert":
                options = json.loads(args.options) if args.options else None
                if args.to == "bundle":
                    data = outputs.bundle(lib, args.id, args.version, (args.formats or "").split(","), options)
                else:
                    data = outputs.convert(lib, args.id, args.version, args.to, args.finish, options)
            else:
                data = {"path": str(outputs.set_reference(lib, args.id, Path(args.file)))}
        except (AssetNotFound, ValueError, OSError) as e:
            _print({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
            return 1
        _print(data, args.json, json.dumps(data, indent=2))
        return 0
    if cmd == "note":
        try:
            if args.note_cmd == "list":
                data = notes.listing(lib, args.id)
                _print(data, args.json, "\n".join(f"{n['id']} {n['state']:<8} {n['version']}  {n['text']}"
                                                   for n in data) or "No notes.")
                return 0
            if args.note_cmd == "shot":
                notes.attach(lib, args.id, args.note, Path(args.file), args.closeup)
                _print({"ok": True}, args.json, "kept")
                return 0
            if args.note_cmd == "add":
                note = notes.add(lib, args.id, args.version, args.text, args.point, args.by, args.detail)
            elif args.note_cmd == "reply":
                note = notes.update(lib, args.id, args.note, reply=args.text, by=args.by)
            else:
                note = notes.update(lib, args.id, args.note, status=args.status)
        except (AssetNotFound, ValueError) as e:
            _print({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
            return 1
        _print(note, args.json, f"{note['id']}: {note['status']}")
        return 0
    if cmd == "approve":
        if args.approve == args.reject:
            _print({"ok": False, "error": "pass exactly one of --approve or --reject"}, args.json,
                   "✗ pass exactly one of --approve or --reject")
            return 1
        try:
            record = lib.get_version(args.id, args.version)
        except AssetNotFound:
            _print({"ok": False, "error": f"version {args.version} of {args.id} not found"}, args.json,
                   f"✗ version {args.version} of {args.id} not found")
            return 1
        gate = next((a for a in record.get("approvals", []) if a.get("stage_id") == args.stage), None)
        if gate is None or gate.get("state") != PENDING:
            message = f"{args.stage} has no decision waiting on {args.id} {args.version}"
            _print({"ok": False, "error": message}, args.json, f"✗ {message}")
            return 1
        state = APPROVED if args.approve else REJECTED
        set_approval(record, args.stage, gate.get("when", "before"), state, args.note or None)
        if state == REJECTED:
            record["status"] = "rejected"
            record["stages"].setdefault(args.stage, {}).update(status="rejected")
        lib.save_version(record)
        _print({"ok": True, "id": args.id, "version": args.version, "stage": args.stage,
                "state": state}, args.json,
               f"{args.stage}: {'approved' if args.approve else 'rejected'}")
        return 0
    if cmd == "approvals":
        if args.all:
            if args.asset:
                _print({"ok": False, "error": "pass either --asset or --all, not both"}, args.json,
                       "✗ pass either --asset or --all, not both")
                return 1
            out = []
            for asset in lib.list():
                for version in asset.get("versions", []):
                    try:
                        pend = lib.pending_approvals(asset["id"], version)
                    except AssetNotFound:
                        continue
                    for a in pend:
                        out.append({**a, "asset": asset["id"], "asset_name": asset["name"],
                                    "version": version})
            _print({"pending": out}, args.json,
                   "\n".join(f"{o['asset']} {o['version']} {o['stage_id']} ({o['when']}): awaiting approval" for o in out)
                   or "No pending approvals")
            return 0
        if not args.asset:
            _print({"ok": False, "error": "give --asset, or use --all"}, args.json,
                   "✗ give --asset, or use --all")
            return 1
        try:
            if args.version:
                record = lib.get_version(args.asset, args.version)
            else:
                record = lib.summary(args.asset)
                latest = record.get("latest_version") or {}
                version = latest.get("version")
                if not version:
                    _print({"ok": False, "error": f"no versions for {args.asset}"}, args.json,
                           f"✗ no versions for {args.asset}")
                    return 1
                record = lib.get_version(args.asset, version)
        except AssetNotFound:
            _print({"ok": False, "error": f"asset {args.asset} not found"}, args.json,
                   f"✗ asset {args.asset} not found")
            return 1
        data = {"asset": args.asset, "version": record["version"], "pending": pending_approvals(record)}
        _print(data, args.json,
               "\n".join(f"{a['stage_id']} ({a['when']}): awaiting approval" for a in data["pending"])
               or "No pending approvals")
        return 0
    if cmd == "disclosure":
        return _disclosure(args, lib)
    if cmd == "export":
        version, src = _exported(lib, args.id, args.version)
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
        _print({"version": version, "copied": copied}, args.json, f"Copied {version} to " + ", ".join(copied))
        return 0
    if cmd == "assets-dir":
        folder = publish.project_folder(lib.root)
        try:
            if not folder:
                raise publish.PublishError("This library isn't inside a project folder")
            marker = folder / "apollo" / "project.json"
            value = (publish.assets_dir(folder) if args.set is None
                     else publish.check_assets_dir(folder, args.set))
            # Written down, so what a person sees is what a run will use.
            write_json(marker, {**read_json(marker), "assets_dir": value})
        except publish.PublishError as e:
            _print({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
            return 1
        _print({"assets_dir": value}, args.json, value)
        return 0
    if cmd == "unreal-engines":
        from tools.core.providers.unreal import engines as installed

        versions = [version for version, _ in installed()]
        _print({"engines": versions}, args.json, "\n".join(versions) or "None found")
        return 0
    if cmd == "engine":
        folder = publish.project_folder(lib.root)
        if not folder:
            error = "This library isn't inside a project folder"
            _print({"ok": False, "error": error}, args.json, f"✗ {error}")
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
        _print({"engine": found, "program": program}, args.json,
               f"{found['id']} {found['version'] or ''}".strip() if found else "No engine project found")
        return 0
    if cmd == "publish":
        version, src = _exported(lib, args.id, args.version)
        try:
            found = src and publish.publish(lib.root, lib.get(args.id), version)
        except (publish.PublishError, OSError) as e:
            _print({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
            return 1
        if not found:
            error = NOT_EXPORTED if not src else "This library isn't inside a project folder"
            _print({"ok": False, "error": error}, args.json, f"✗ {error}")
            return 1
        _print(found, args.json, f"Published {version} to {found['folder']}")
        return 0
    if cmd == "roblox":
        version, src = _exported(lib, args.id, args.version)
        if not src:
            print(NOT_EXPORTED, file=sys.stderr)
            return 1
        package = next(p for p in src.iterdir() if p.is_dir())
        try:
            report = roblox.export_package(package, Path(args.to).expanduser() / f"{package.name}-{version}-roblox",
                                           kind=args.kind, height_studs=args.height_studs,
                                           longest_studs=args.longest_studs)
        except roblox.RobloxError as e:
            _print({"ok": False, "error": str(e)}, args.json, f"✗ {e}")
            return 1
        lines = [f"Roblox copy of {version} in {report['folder']}"]
        for model in report["models"]:
            size = " x ".join(f"{v:g}" for v in model["size_studs"] or [])
            lines.append(f"{model['name']}: {model['triangles']:,} triangles, {size} studs")
            lines += [f"  {c['level']}: {c['text']}" for c in model["checks"]]
        _print({"version": version, **report}, args.json, "\n".join(lines))
        return 0
    return 1


def _object(text: str) -> dict:
    value = json.loads(text)
    if not isinstance(value, dict):
        raise ValueError("expected a JSON object")
    return value


def _meant(lib, cmd: str, args):
    """What an asset is for: its own details, the project's defaults, variations and batches."""
    if cmd == "set":
        return lib.update(args.id, _object(args.changes))
    if cmd == "defaults":
        return lib.defaults(_object(args.changes) if args.changes else None)
    if cmd == "derive":
        source = lib.get(args.from_asset)
        lib.get_version(args.from_asset, args.from_version)
        record = lib.update(args.id, {
            **{k: source[k] for k in ("kind", "target", "tier", "style", "tags") if source.get(k)},
            "derived_from": {"asset": args.from_asset, "version": args.from_version, "change": args.change[:4000]}})
        reference = outputs.reference_of(lib, args.from_asset)
        if reference:
            outputs.set_reference(lib, args.id, reference)
        notes.seed(lib, args.id, args.from_asset if args.copy_notes else None, args.change)
        return record
    if args.batch_cmd == "new":
        return batch.create(lib, _object(args.spec))
    if args.batch_cmd == "show":
        return batch.show(lib, args.batch_id)
    return batch.listing(lib)


def _publish_to(lib) -> str | None:
    """Where publishing puts files, or None when the library isn't in a project folder."""
    folder = publish.project_folder(lib.root)
    try:
        return publish.assets_dir(folder) if folder else None
    except publish.PublishError:
        return None


def _publishing(lib, asset_id: str) -> dict:
    """The version that can be published, and the one the game has."""
    if not publish.project_folder(lib.root):
        return {}
    return {"packaged": _exported(lib, asset_id, None)[0], "published": publish.published(lib.root, asset_id)}


NOT_EXPORTED = "No exported version found: run the pipeline to the package stage first"


def _exported(lib, asset_id: str, wanted: str | None) -> tuple[str | None, Path | None]:
    """The newest (or the wanted) version that has a package, and its export folder."""
    asset = lib.get(asset_id)
    exports = lib.asset_dir(asset_id) / "exports"
    for ver in [wanted] if wanted else list(reversed(asset["versions"])):
        # A run may have named another engine than the asset's: look under each.
        preferred = exports / asset.get("engine", "godot") / ver
        found = [preferred] if preferred.is_dir() else sorted(exports.glob(f"*/{ver}"))
        if found:
            return ver, found[0]
    return None, None


def _benchmark(args) -> int:
    from datetime import datetime, timezone
    import concurrent.futures
    import resource
    import tempfile
    from pathlib import Path

    from tools.core.assets import Library
    from tools.core.pipeline import run as run_pipeline
    from tools.core.pipelines import get
    from tools.core.providers import default_registry

    registry = default_registry()
    try:
        pipe = get(args.pipeline)
    except KeyError as e:
        _print({"ok": False, "error": str(e)}, args.json, f"✗ no such pipeline: {e}")
        return 1

    concurrency = max(1, args.concurrency)
    params = {"source": "procedural", "recipe": "crate", "seed": 1,
              "target_height_m": "1.0", "max_triangles": "5000", "name": f"bench-{args.pipeline}"}
    params.update(_params(args.param))

    def _run_one(_idx: int) -> dict:
        lib = Library(Path(tempfile.mkdtemp(prefix=f"apollo-bench-{args.pipeline}-{_idx}-")))
        asset = lib.create(f"bench-{args.pipeline}", category="prop", engine="godot")
        asset_params = dict(params)
        asset_params["name"] = asset["name"]
        version = lib.new_version(asset["id"], pipe.id, asset_params)["version"]

        start_wall = datetime.now(timezone.utc)
        result = run_pipeline(lib, asset["id"], version, pipe, registry,
                              cancelled=lambda: False, allow_remote=False, log=lambda m: None)
        end_wall = datetime.now(timezone.utc)
        wall_seconds = (end_wall - start_wall).total_seconds()

        stages_out = []
        for sid, st in (result.get("stages") or {}).items():
            stages_out.append({
                "id": sid,
                "status": st.get("status"),
                "seconds": st.get("seconds"),
                "provider": st.get("provider"),
            })
        stages_out.sort(key=lambda s: s["id"])
        return {
            "ok": result["status"] == "completed",
            "pipeline": pipe.id,
            "version": version,
            "status": result["status"],
            "level": result.get("level"),
            "validation_passed": bool((result.get("validation") or {}).get("passed")),
            "wall_seconds": round(wall_seconds, 3),
            "stages": stages_out,
            "params": asset_params,
            "run_at": end_wall.isoformat(),
        }

    if concurrency == 1:
        results = [_run_one(0)]
        aggregate_tps = None
        batch_seconds = None
    else:
        t0 = datetime.now(timezone.utc)
        with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as ex:
            results = list(ex.map(_run_one, range(concurrency)))
        t1 = datetime.now(timezone.utc)
        total_stages = sum(len(r["stages"]) for r in results)
        batch_seconds = round((t1 - t0).total_seconds(), 3)
        aggregate_tps = round(total_stages / batch_seconds, 3) if batch_seconds > 0 else None

    ok = all(r["ok"] for r in results)
    statuses = {r["status"] for r in results}
    status = "completed" if statuses == {"completed"} else (statuses.pop() if len(statuses) == 1 else "mixed")
    wall_seconds = max(r["wall_seconds"] for r in results)

    out = {
        "ok": ok,
        "pipeline": pipe.id,
        "concurrency": concurrency,
        "runs": results,
        "status": status,
        "level": results[0].get("level"),
        "validation_passed": all(r["validation_passed"] for r in results),
        "wall_seconds": round(wall_seconds, 3),
        "batch_seconds": round((t1 - t0).total_seconds(), 3) if concurrency > 1 else None,
        "aggregate_stages_per_second": aggregate_tps,
        "machine": _machine_summary(),
        "params": params,
        "run_at": results[0]["run_at"],
    }
    stage_text = "; ".join(f"{r['version'][:8]}={r['wall_seconds']}s ({r['status']})" for r in results)
    agg_text = f" | aggregate {aggregate_tps} stages/s" if aggregate_tps else ""
    _print(out, args.json,
           f"{pipe.id}: {status} x{concurrency} in {wall_seconds:.2f}s max per run "
           f"(batch {out['batch_seconds']:.2f}s){agg_text} | {stage_text}")

    for r in results:
        _append_baseline(args.baseline, r)
    return 0 if ok else 1


def _qa(args) -> int:
    import os
    import subprocess

    cwd = Path(__file__).resolve().parents[2]  # packages/pipeline
    check = cwd / "tools" / "qa" / "check.mjs"
    if not check.exists():
        _print({"ok": False, "error": f"qa harness not found: {check}"}, args.json,
               f"✗ qa harness not found: {check}")
        return 1
    cmd = ["node", str(check), args.url, args.label]
    if args.quick:
        cmd.append("--quick")
    try:
        result = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                                timeout=300)
    except subprocess.TimeoutExpired:
        _print({"ok": False, "error": "qa check timed out after 300 s"}, args.json,
               "✗ qa check timed out after 300 s")
        return 1
    report_path = cwd / "qa" / "out" / args.label / "report.json"
    report = None
    if report_path.exists():
        try:
            report = json.loads(report_path.read_text())
        except Exception:
            pass
    out = {"ok": result.returncode == 0, "stdout": result.stdout, "stderr": result.stderr,
           "report": report}
    if args.json:
        _print(out, True, "")
    else:
        print(result.stdout, end="")
        if result.stderr:
            print(result.stderr, end="", file=sys.stderr)
    return result.returncode


def _machine_summary() -> dict:
    from tools.core.hardware import probe
    hw = probe()
    return {"os": hw.os, "arch": hw.arch, "cpu": hw.cpu, "memory_gb": hw.memory_gb,
            "python": hw.python}


def _append_baseline(path_str: str, entry: dict) -> None:
    from pathlib import Path
    path = Path(path_str)
    try:
        data = json.loads(path.read_text()) if path.exists() else []
    except Exception:
        data = []
    if not isinstance(data, list):
        data = []
    data.append(entry)
    path.write_text(json.dumps(data, indent=2) + "\n")


# --- upgrade guidance -----------------------------------------------------------

# Minimums from docs/DEVELOPMENT.md §1. Keep them in code so they can be unit-tested.
UPGRADE_MINIMUMS = {
    "node": ("20.0.0", "Node.js runtime for the web app"),
    "python": ("3.11.0", "Python runtime for the backend tools"),
    "blender": ("4.2.0", "Blender headless for processing and rigging"),
    "godot": ("4.3.0", "Godot headless for the import check"),
    "ffmpeg": (None, "ffmpeg/ffprobe for audio processing"),
}

_UPGRADE_TOOL_COMMANDS = {
    "node": ["node", "--version"],
    "python": ["python3", "--version"],
    "blender": ["blender", "--version"],
    "godot": ["godot", "--version"],
    "ffmpeg": ["ffmpeg", "-version"],
}


def _parse_version(text: str) -> tuple[int, ...] | None:
    """Pull the leading dotted-integer version (e.g. '4.7.2' from '4.7.2.stable...')."""
    import re
    m = re.search(r"(\d+(?:\.\d+){0,3})", text)
    if not m:
        return None
    return tuple(int(part) for part in m.group(1).split("."))


def _version_ok(installed: tuple[int, ...] | None, minimum: tuple[int, ...] | None) -> bool:
    if minimum is None:
        return installed is not None
    if installed is None:
        return False
    return installed >= minimum


def _tool_entry(name: str) -> dict:
    minimum_str, _purpose = UPGRADE_MINIMUMS[name]
    minimum = tuple(int(p) for p in minimum_str.split(".")) if minimum_str else None
    installed_str = None
    installed_tuple = None
    source = "not found"
    try:
        cmd = _UPGRADE_TOOL_COMMANDS[name]
        from tools.core.locate import find
        exe = find(cmd[0])
        if exe:
            import subprocess
            out = subprocess.run([exe, cmd[1]], capture_output=True, text=True, timeout=15)
            text = (out.stdout or out.stderr or "").strip()
            source = f"{exe} --{cmd[1]}"
            installed_tuple = _parse_version(text)
            installed_str = text.splitlines()[0] if text else None
    except Exception as exc:  # pragma: no cover - defensive
        source = f"error: {exc}"
    minimum_display = minimum_str or "any"
    ok = _version_ok(installed_tuple, minimum)
    return {
        "tool": name,
        "minimum": minimum_display,
        "installed": installed_str,
        "installed_parsed": [int(p) for p in installed_tuple] if installed_tuple else None,
        "source": source,
        "ok": ok,
    }


def _upgrade(args) -> int:
    from tools.core.hardware import probe

    hw = probe()
    results = [_tool_entry(name) for name in UPGRADE_MINIMUMS]
    ok_all = all(r["ok"] for r in results)

    out = {
        "ok": ok_all,
        "machine": {
            "os": hw.os,
            "os_version": hw.os_version,
            "arch": hw.arch,
            "cpu": hw.cpu,
            "memory_gb": hw.memory_gb,
            "python": hw.python,
        },
        "tools": results,
        "minimums_source": "docs/DEVELOPMENT.md §1",
    }
    if args.json:
        _print(out, True, "")
        return 0 if ok_all else 1

    lines = ["Apollo upgrade guidance (minimums from docs/DEVELOPMENT.md §1)"]
    worst = max(len(r["tool"]) for r in results)
    for r in results:
        mark = "✓" if r["ok"] else "✗"
        inst = r["installed"] or "not found"
        lines.append(f"  {mark} {r['tool']:<{worst}} minimum {r['minimum']:<10} installed {inst}")
    lines.append("")
    lines.append("All minimums met." if ok_all else "Some minimums are not met — see the ✗ entries above.")
    _print(out, False, "\n".join(lines))
    return 0 if ok_all else 1