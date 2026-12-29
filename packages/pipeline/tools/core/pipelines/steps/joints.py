"""The steps that take a rig and move its joints."""

from __future__ import annotations

import json

from tools.core import joints
from tools.core.pipeline import RunState
from tools.core.pipelines.steps.versions import take
from tools.core.providers import StageContext, StageOutput
from tools.core.storage import read_json


def joint_base(state: RunState, ctx: StageContext) -> StageOutput:
    """The rigged model an earlier version made, before its motions."""
    version = ctx.params["version"]
    wanted = {"mesh": "rig:mesh", "report": "rig:report"}
    _, files, kinds, licences = take(state, ctx, version, wanted, tuple(wanted))
    return StageOutput(files, kinds=kinds, licences=licences, metadata={"from_version": version})


def move_joints(state: RunState, ctx: StageContext) -> StageOutput:
    out, report = ctx.work_dir / "character.glb", ctx.work_dir / "rig.json"
    moves = joints.parse(ctx.params["joints"])
    joints.move(ctx.inputs["mesh"], out, moves)
    data = read_json(ctx.inputs["report"])
    data["moved_joints"] = {**data.get("moved_joints", {}), **{k: list(v) for k, v in moves.items()}}
    report.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return StageOutput(
        {"mesh": out, "report": report},
        kinds={"mesh": "mesh.glb", "report": "report.json"},
        metadata={"moved": sorted(moves)},
    )
