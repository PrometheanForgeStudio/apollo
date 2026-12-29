"""The step that packages the props of a sheet."""

from __future__ import annotations

import json
import shutil

from tools.core.pipeline import RunState
from tools.core.pipelines.steps.package import licences_md
from tools.core.providers import StageContext, StageOutput
from tools.core.storage import now, slug


def sheet_props(state: RunState, made: str) -> list[str]:
    """The prop names the split made, in reading order."""
    return sorted(
        a["name"]
        for a in state.record["artifacts"].values()
        if a["stage"] == made and a["name"].startswith("prop_") and "_lod" not in a["name"]
    )


def package_sheet(state: RunState, ctx: StageContext) -> StageOutput:
    record = state.record
    asset = state.library.get(record["asset_id"])
    engine = record["params"].get("engine") or asset.get("engine", "godot")
    name = slug(asset["name"])
    pkg = ctx.work_dir / name
    pkg.mkdir(parents=True)
    files = {}
    made = record["validation"].get("stage") or "props"
    for art in record["artifacts"].values():
        if art["stage"] == made and art["kind"] == "mesh.glb":
            prop = art["name"].removeprefix("web_").replace("_lod", "_LOD")
            suffix = ".web.glb" if art["name"].startswith("web_") else ".glb"
            files[art["name"]] = pkg / f"{name}_{prop}{suffix}"
            shutil.copy2(state.version_dir / art["path"], files[art["name"]])
    files["validation"] = pkg / "validation.json"
    shutil.copy2(state.version_dir / record["validation"]["report"], files["validation"])
    main = record["artifacts"][f"{made}:{sheet_props(state, made)[0]}"]
    files["licences"] = pkg / "LICENSES.md"
    files["licences"].write_text(licences_md(record, main))
    manifest = {
        "schema": "apollo.asset-manifest/1",
        "exported_at": now(),
        "engine": engine,
        "asset": {k: asset[k] for k in ("id", "name", "category", "brief", "tags")},
        "version": record["version"],
        "pipeline": record["pipeline"],
        "params": record["params"],
        "plan": record["plan"],
        "artifacts": record["artifacts"],
        "validation": record.get("validation"),
        "licence": main.get("licence"),
        "files": {k: p.name for k, p in files.items()},
    }
    files["manifest"] = pkg / f"{name}.asset-manifest.json"
    files["manifest"].write_text(json.dumps(manifest, indent=2))
    dest = state.library.asset_dir(record["asset_id"]) / "exports" / engine / record["version"]
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(pkg, dest / name)
    kinds = {k: "mesh.glb" for k in files if k.startswith(("prop_", "web_"))}
    return StageOutput(
        files,
        kinds={**kinds, "manifest": "report.json", "licences": "text.markdown", "validation": "report.json"},
        metadata={"export_dir": str(dest / name)},
    )
