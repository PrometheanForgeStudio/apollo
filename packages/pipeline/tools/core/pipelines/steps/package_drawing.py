"""The step that packages a drawing: the SVG and its picture, under the asset's name."""

from __future__ import annotations

import json
import shutil

from tools.core.pipeline import RunState
from tools.core.pipelines.steps.package import licences_md
from tools.core.pipelines.steps.versions import stage_of
from tools.core.providers import StageContext, StageOutput
from tools.core.storage import now, slug


def package_drawing(state: RunState, ctx: StageContext) -> StageOutput:
    record = state.record
    asset = state.library.get(record["asset_id"])
    engine = record["params"].get("engine") or asset.get("engine", "godot")
    name = slug(asset["name"])
    pkg = ctx.work_dir / name
    pkg.mkdir(parents=True)
    made = stage_of(state, ctx.inputs["image"])
    files, kinds = {}, {}
    for key, suffix in (("vector", ".svg"), ("drawing", ".png")):
        art = record["artifacts"][f"{made}:{key}"]
        files[key] = pkg / f"{name}{suffix}"
        shutil.copy2(state.version_dir / art["path"], files[key])
        kinds[key] = art["kind"]
    main = record["artifacts"][f"{made}:drawing"]
    files["validation"] = pkg / "validation.json"
    shutil.copy2(state.version_dir / record["validation"]["report"], files["validation"])
    files["licences"] = pkg / "LICENSES.md"
    files["licences"].write_text(licences_md(record, main), encoding="utf-8")
    manifest = {"schema": "apollo.asset-manifest/1", "exported_at": now(), "engine": engine,
                "asset": {k: asset[k] for k in ("id", "name", "category", "brief", "tags")},
                "version": record["version"], "parent": record.get("parent"), "pipeline": record["pipeline"],
                "params": record["params"], "plan": record["plan"], "artifacts": record["artifacts"],
                "validation": record.get("validation"), "licence": main.get("licence"),
                "files": {k: p.name for k, p in files.items()}}
    files["manifest"] = pkg / f"{name}.asset-manifest.json"
    files["manifest"].write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    dest = state.library.asset_dir(record["asset_id"]) / "exports" / engine / record["version"]
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(pkg, dest / name)
    return StageOutput(files, kinds={**kinds, "manifest": "report.json", "licences": "text.markdown",
                                     "validation": "report.json"}, metadata={"export_dir": str(dest / name)})
