"""The steps that start a head graft."""

from __future__ import annotations

from tools.core.pipeline import RunState, StageFailed
from tools.core.pipelines.params import positive_number
from tools.core.pipelines.steps.versions import take
from tools.core.providers import StageContext, StageOutput

# What a graft is made from, by the graft stage's input names: the stage and artifact that made it.
GRAFT_INPUTS = {
    "body": "body-process:mesh",
    "rig": "body-rig:mesh",
    "cutout": "cutout:image",
    "head": "head-process:mesh",
    "head_cutout": "head-cutout:image",
    "crop": "head-crop:report",
}


def graft_base(state: RunState, ctx: StageContext) -> StageOutput:
    """The body and head an earlier hero version built, to graft them again."""
    version = ctx.params["version"]
    old = state.library.get_version(state.record["asset_id"], version)
    if not any(r["id"] == "graft" for r in old.get("plan", [])):
        raise StageFailed(f"{version} has no hero face to graft again")
    # A version that was itself grafted again holds them under its own base stage.
    wanted = {
        name: f"base:{name}" if f"base:{name}" in old["artifacts"] else ref for name, ref in GRAFT_INPUTS.items()
    }
    _, files, kinds, licences = take(state, ctx, version, wanted, tuple(wanted))
    return StageOutput(files, kinds=kinds, licences=licences, metadata={"from_version": version})


def neck_cut(p: dict) -> float | None:
    cut = positive_number(p, "neck_cut", None)
    if cut is not None and not 0 < cut < 100:
        raise ValueError(f"neck_cut is a percentage of the model's height, between 0 and 100, not {cut:g}")
    return cut
