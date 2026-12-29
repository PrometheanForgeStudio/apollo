"""The steps that start and finish a new skin."""

from __future__ import annotations

import shutil

from tools.core import glb
from tools.core.pipeline import RunState, StageFailed
from tools.core.pipelines.steps.reuse_version import SKIN_SOURCE
from tools.core.pipelines.steps.versions import take
from tools.core.providers import StageContext, StageOutput
from tools.core.storage import read_json


def skin_base(state: RunState, ctx: StageContext) -> StageOutput:
    """The model to repaint: its finished mesh, processed mesh, saved shape and pictures."""
    version = ctx.params["version"]
    old = state.library.get_version(state.record["asset_id"], version)
    if any(r["id"] == "graft" for r in old.get("plan", [])):
        raise StageFailed(f"{version} has a hero face, which a skin cannot repaint yet: use the version without it")
    gate = next((r for r in old.get("plan", []) if r["id"] == "validate"), None)
    if gate is None:
        raise StageFailed(f"{version} is not a model a skin can start from")
    if not old["artifacts"].get("source:shape"):
        raise StageFailed(
            f"{version} kept no shape to repaint: it was made before skins, or without a saved "
            "shape. Make it again from the same picture"
        )
    wanted = {
        "mesh": "process:mesh",
        "report": "process:report",
        "final": gate["inputs"]["mesh"],
        "final_report": gate["inputs"]["processing"],
        **SKIN_SOURCE,
    }
    _, files, kinds, licences = take(state, ctx, version, wanted, tuple(k for k in wanted if k != "input_back"))
    if read_json(files["shape_info"]).get("views") not in (1, 2):
        raise StageFailed("skins need a model made from one or two pictures, not four views")
    if ctx.params["back"] != ("input_back" in files):
        raise StageFailed("the back_view or back_image of this run does not match the model being repainted")
    return StageOutput(files, kinds=kinds, licences=licences, metadata={"from_version": version})


def skin_rig(state: RunState, ctx: StageContext) -> StageOutput:
    """The new paint on the rigged model: mesh, weights and motions stay byte for byte."""
    out, report = ctx.work_dir / "character.glb", ctx.work_dir / "rig.json"
    glb.repaint(ctx.inputs["final"], out, {r: ctx.inputs[r] for r in ("colour", "orm") if r in ctx.inputs})
    shutil.copy2(ctx.inputs["report"], report)
    return StageOutput({"mesh": out, "report": report}, kinds={"mesh": "mesh.glb", "report": "report.json"})
