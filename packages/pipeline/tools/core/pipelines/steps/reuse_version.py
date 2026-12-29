"""The step that takes an earlier version's mesh."""

from __future__ import annotations

import json

from tools.core.pipeline import RunState, StageFailed
from tools.core.pipelines.steps.versions import take
from tools.core.providers import StageContext, StageOutput
from tools.core.storage import read_json

# What the source stage keeps so a model can take new skins.
SKIN_SOURCE = {name: f"source:{name}" for name in ("shape", "shape_info", "input", "input_back")}


def reuse_version(state: RunState, ctx: StageContext) -> StageOutput:
    """An earlier version's processed mesh, with what a repaint or a later skin needs."""
    version = ctx.params["version"]
    if any(r["id"] == "graft" for r in state.library.get_version(state.record["asset_id"], version).get("plan", [])):
        raise StageFailed(f"{version} has a hero face, which a spot fix would lose: fix the version without it")
    wanted = {
        "mesh": "process:mesh",
        "report": "process:report",
        "cameras": "source:cameras",
        "picture": "source:picture",
        "picture_back": "source:picture_back",
        **SKIN_SOURCE,
    }
    _, files, kinds, licences = take(state, ctx, version, wanted, ("mesh", "report"))
    # The cameras and the pictures they name, in one file: a model not made from a picture has none.
    views: dict = {}
    if "cameras" in files and "picture" in files:
        views = {
            "transforms": read_json(files["cameras"]),
            "pictures": [files[n].name for n in ("picture", "picture_back") if n in files],
        }
    files["views"] = ctx.work_dir / "views.json"
    files["views"].write_text(json.dumps(views), encoding="utf-8")
    kinds["views"] = "report.json"
    return StageOutput(files, kinds=kinds, licences=licences, metadata={"from_version": version})
