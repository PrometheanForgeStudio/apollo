"""The step that packages a model, and the licence note of every package."""

from __future__ import annotations

import json
import shutil

from tools.core.pipeline import RunState
from tools.core.providers import StageContext, StageOutput
from tools.core.storage import now, slug


def licences_md(record: dict, main: dict) -> str:
    lic = main.get("licence") or {}
    lines = [
        f"# Licences: {record['asset_id']} {record['version']}",
        "",
        f"Overall classification: **{lic.get('classification', 'unknown')}**",
        "",
        "This file records what Apollo knows. It is not legal advice; unknown means nobody has checked.",
        "",
    ]
    if lic.get("conditions"):
        lines += ["## Conditions", ""] + [f"- {c}" for c in lic["conditions"]] + [""]
    lines += [
        "## Components",
        "",
        "| Component | Classification | Code | Weights | Output terms | Source | Verified |",
        "|---|---|---|---|---|---|---|",
    ]
    for c in lic.get("components", []):
        lines.append(
            f"| {c['component']} | {c['classification']} | {c.get('code_licence') or ''} | {c.get('weights_licence') or ''} "
            f"| {c.get('output_terms') or ''} | {c.get('source_url') or ''} | {c.get('verified_on') or 'no'} |"
        )
    return "\n".join(lines) + "\n"


def package_model(state: RunState, ctx: StageContext) -> StageOutput:
    record = state.record
    asset = state.library.get(record["asset_id"])
    engine = record["params"].get("engine") or asset.get("engine", "godot")
    main_ref = ctx.params["main"]
    main = record["artifacts"][main_ref]
    name = slug(asset["name"])
    pkg = ctx.work_dir / name
    pkg.mkdir(parents=True)
    glb_path = pkg / f"{name}.glb"
    shutil.copy2(state.version_dir / main["path"], glb_path)
    files = {"mesh": glb_path}
    made = {state.version_dir / a["path"]: a for a in record["artifacts"].values()}
    wired = {port: made[path] for port, path in ctx.inputs.items()}
    for level in (1, 2, 3):
        lod = wired.get(f"lod{level}") or record["artifacts"].get(f"lods:lod{level}")
        if lod:
            files[f"lod{level}"] = pkg / f"{name}_LOD{level}.glb"
            shutil.copy2(state.version_dir / lod["path"], files[f"lod{level}"])
    web_kinds = {}
    web = [a for port, a in wired.items() if port.startswith("web")]
    for art in web or [a for a in record["artifacts"].values() if a["stage"] == "web"]:
        if art["kind"] == "mesh.glb":
            suffix = "" if art["name"] == "mesh" else art["name"].replace("lod", "_LOD")
            key = f"web_{art['name']}"
            files[key] = pkg / f"{name}{suffix}.web.glb"
            shutil.copy2(state.version_dir / art["path"], files[key])
            web_kinds[key] = "mesh.glb"
    for key, fname in (("validation", "validation.json"), ("engine_validation", "engine-validation.json")):
        if record.get(key):
            shutil.copy2(state.version_dir / record[key]["report"], pkg / fname)
            files[key] = pkg / fname
    (pkg / "LICENSES.md").write_text(licences_md(record, main))
    files["licences"] = pkg / "LICENSES.md"
    manifest = {
        "schema": "apollo.asset-manifest/1",
        "exported_at": now(),
        "engine": engine,
        "asset": {k: asset[k] for k in ("id", "name", "category", "brief", "tags")},
        "version": record["version"],
        "parent": record.get("parent"),
        "pipeline": record["pipeline"],
        "params": record["params"],
        "plan": record["plan"],
        "stages": {
            k: {kk: v.get(kk) for kk in ("status", "provider", "seconds", "attempts")}
            for k, v in record["stages"].items()
        },
        "artifacts": record["artifacts"],
        "validation": record.get("validation"),
        "engine_validation": record.get("engine_validation"),
        "licence": main.get("licence"),
        "files": {k: p.name for k, p in files.items()},
    }
    mpath = pkg / f"{name}.asset-manifest.json"
    mpath.write_text(json.dumps(manifest, indent=2))
    files["manifest"] = mpath
    # The library copy of the export, beside the asset (not inside the game repo: that is `asset export --to`).
    dest = state.library.asset_dir(record["asset_id"]) / "exports" / engine / record["version"]
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(pkg, dest / name)
    return StageOutput(
        files,
        kinds={
            **web_kinds,
            "mesh": "mesh.glb",
            "lod1": "mesh.glb",
            "lod2": "mesh.glb",
            "lod3": "mesh.glb",
            "manifest": "report.json",
            "licences": "text.markdown",
            "validation": "report.json",
            "engine_validation": "report.json",
        },
        metadata={"export_dir": str(dest / name)},
    )
