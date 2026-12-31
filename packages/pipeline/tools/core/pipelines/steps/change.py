"""The steps of a change script."""

from __future__ import annotations

from tools.core.values import SCRIPT_LIMIT
from tools.core import glb
from tools.core.pipeline import RunState, StageFailed
from tools.core.pipelines.steps.versions import take
from tools.core.providers import StageContext, StageOutput



def change_base(state: RunState, ctx: StageContext) -> StageOutput:
    version = ctx.params["version"]
    old = state.library.get_version(state.record["asset_id"], version)
    main = old.get("main_artifact")
    if old.get("pipeline") == "prop-sheet-3d":
        raise StageFailed("changing a prop sheet is not supported yet")
    if old["artifacts"].get(main, {}).get("kind") != "mesh.glb":
        raise StageFailed(f"{version} has no model to change")
    _, files, kinds, licences = take(state, ctx, version, {"mesh": main}, ("mesh",))
    return StageOutput(files, kinds=kinds, licences=licences, metadata={"from_version": version})


def keep_rig(state: RunState, ctx: StageContext) -> StageOutput:
    """A script may reshape or animate a rigged model, but not lose its bones or motions."""
    lost = []
    before, after = glb.load(ctx.inputs["before"])[0], glb.load(ctx.inputs["after"])[0]
    for what, names in (
        ("bones", lambda d: {d["nodes"][j].get("name") for s in d.get("skins", []) for j in s["joints"]}),
        ("animations", lambda d: {a.get("name") for a in d.get("animations", [])}),
    ):
        gone = sorted(str(n) for n in names(before) - names(after))
        if gone:
            lost.append(f"{what} {', '.join(gone[:8])}")
    if lost:
        raise StageFailed("the script lost " + " and ".join(lost))
    return StageOutput({})


def change_script(state: RunState, ctx: StageContext) -> StageOutput:
    """The script as a file, so that it can be read before it is approved."""
    out = ctx.work_dir / "change.py"
    out.write_text(ctx.params["script"], encoding="utf-8")
    return StageOutput({"script": out}, kinds={"script": "text.python"})
