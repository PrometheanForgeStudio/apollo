"""The step that folds loose parts into the skin."""

from __future__ import annotations

import shutil

from muse import glb
from hephaestus import procs
from hephaestus.pipeline import RunState, StageFailed
from hephaestus.providers import StageContext, StageOutput
from muse.models.kiln_rig import provider as kiln_rig
from muse.providers.blender import blender_exe


def bind_parts(state: RunState, ctx: StageContext) -> StageOutput:
    """Eyes or props hung off a bone become part of the skin, which every motion tool reads."""
    out = ctx.work_dir / "character.glb"
    parts = glb.rigid_parts(ctx.inputs["mesh"])
    if parts:
        exe = blender_exe()
        if not exe:
            raise StageFailed("Blender not found (set APOLLO_BLENDER)")
        try:
            procs.run(
                [
                    exe,
                    "--background",
                    "--factory-startup",
                    "--python-exit-code",
                    "1",
                    "--python",
                    kiln_rig.KILN / "bind_rigid_parts.py",
                    "--",
                    ctx.inputs["mesh"],
                    out,
                ],
                ctx.log,
                cwd=ctx.work_dir,
                timeout_s=900,
                cancelled=ctx.cancelled,
            )
        except procs.ProcessFailed as e:
            raise StageFailed(str(e)) from None
    else:
        shutil.copy2(ctx.inputs["mesh"], out)
    return StageOutput({"mesh": out}, kinds={"mesh": "mesh.glb"}, metadata={"bound": parts})
