"""The step that packages sprites."""

from __future__ import annotations

import json
import shutil

from tools.core.pipeline import RunState
from tools.core.pipelines.steps.package import licences_md
from tools.core.pipelines.steps.versions import stage_of
from tools.core.providers import StageContext, StageOutput
from tools.core.storage import now, slug


def package_sprites(state: RunState, ctx: StageContext) -> StageOutput:
    record = state.record
    asset = state.library.get(record["asset_id"])
    engine = record["params"].get("engine") or asset.get("engine", "godot")
    name = slug(asset["name"])
    pkg = ctx.work_dir / name
    pkg.mkdir(parents=True)
    files, kinds = {}, {}
    made = stage_of(state, ctx.inputs["atlas"])
    for art in record["artifacts"].values():
        if art["stage"] == made and art["name"] != "report":
            fname = {"atlas_map": "atlas.json", "atlas": "atlas.png"}.get(
                art["name"], f"{art['name'][:-4]}.svg" if art["kind"] == "image.svg" else f"{art['name']}.png"
            )
            files[art["name"]] = pkg / fname
            shutil.copy2(state.version_dir / art["path"], files[art["name"]])
            kinds[art["name"]] = art["kind"]
    files["validation"] = pkg / "validation.json"
    shutil.copy2(state.version_dir / record["validation"]["report"], files["validation"])
    main = record["artifacts"][f"{made}:atlas"]
    files["licences"] = pkg / "LICENSES.md"
    files["licences"].write_text(licences_md(record, main), encoding="utf-8")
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
        "artifacts": record["artifacts"],
        "validation": record.get("validation"),
        "licence": main.get("licence"),
        "files": {k: p.name for k, p in files.items()},
    }
    files["manifest"] = pkg / f"{name}.asset-manifest.json"
    files["manifest"].write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    dest = state.library.asset_dir(record["asset_id"]) / "exports" / engine / record["version"]
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(pkg, dest / name)
    return StageOutput(
        files,
        kinds={**kinds, "manifest": "report.json", "licences": "text.markdown", "validation": "report.json"},
        metadata={"export_dir": str(dest / name)},
    )
