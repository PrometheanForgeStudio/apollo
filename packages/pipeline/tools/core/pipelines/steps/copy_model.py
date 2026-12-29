"""The steps that copy a model and add finishes to it."""

from __future__ import annotations

import json
from pathlib import Path

from tools.core import finishes
from tools.core.licensing import LicenceRecord
from tools.core.pipeline import RunState, StageFailed
from tools.core.pipelines.steps.versions import take
from tools.core.providers import StageContext, StageOutput
from tools.core.providers.importer import take_model


def copy_model(state: RunState, ctx: StageContext) -> StageOutput:
    """A model from a file, or from another asset's version with its licence records. With
    `base_version` the file is that version worked on elsewhere: its licences and finishes stay."""
    out = ctx.work_dir / "mesh.glb"
    licences: list[LicenceRecord] = []
    base = None
    if ctx.params.get("base_version"):
        old = state.library.get_version(state.record["asset_id"], ctx.params["base_version"])
        _, files, _, licences = take(
            state, ctx, ctx.params["base_version"], {"before": old.get("main_artifact")}, ("before",)
        )
        base = files["before"]
    if ctx.params.get("from_asset"):
        old = state.library.get_version(ctx.params["from_asset"], ctx.params["from_version"])
        art = old["artifacts"].get(old.get("main_artifact") or "")
        if not art or art.get("kind") != "mesh.glb":
            raise StageFailed("that version has no model")
        source = state.library.version_dir(ctx.params["from_asset"], ctx.params["from_version"]) / art["path"]
        licences = [LicenceRecord.from_dict(c) for c in (art.get("licence") or {}).get("components", [])]
    else:
        source = Path(ctx.params["path"]).expanduser()
        if not source.is_file():
            raise StageFailed(f"no such file: {source}")
        # Nobody has checked where an imported file came from.
        licences = [*licences, LicenceRecord("Imported model", "unknown")]
    try:
        take_model(source, out, ctx.work_dir)
        if base:
            finishes.carry_over(base, out)  # Blender's export knows no variants
    except ValueError as e:
        raise StageFailed(str(e)) from None
    kept = {"before": base} if base else {}
    return StageOutput({"mesh": out, **kept}, kinds={k: "mesh.glb" for k in ("mesh", *kept)}, licences=licences)


def finish_model(state: RunState, ctx: StageContext) -> StageOutput:
    out = ctx.work_dir / "finishes.glb"
    try:
        report = finishes.add_finishes(ctx.inputs["mesh"], out, json.loads(ctx.params["finishes"]))
    except ValueError as e:
        raise StageFailed(str(e)) from None
    return StageOutput({"mesh": out}, kinds={"mesh": "mesh.glb"}, metadata=report)
