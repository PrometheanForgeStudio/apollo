"""The step that turns a model to face forward."""

from __future__ import annotations

from tools.core import glb
from tools.core.pipeline import RunState
from tools.core.providers import StageContext, StageOutput

# How far to turn a model so the head it shows in its picture ends up pointing forward (+Z).
FACING = {"front": 0, "left": 90, "right": -90, "back": 180}


def face_front(state: RunState, ctx: StageContext) -> StageOutput:
    out = ctx.work_dir / "turned.glb"
    degrees = ctx.params["degrees"]
    # An animal drawn from the side rarely comes back dead straight, and the rigger needs it to.
    squared = glb.symmetry_yaw(ctx.inputs["mesh"], degrees) if ctx.params.get("square") else 0.0
    glb.turn(ctx.inputs["mesh"], out, degrees + squared)
    return StageOutput({"mesh": out}, kinds={"mesh": "mesh.glb"}, metadata={"turned_deg": degrees + squared})
