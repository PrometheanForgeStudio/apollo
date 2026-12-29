"""The step that names bones as Unity does."""

from __future__ import annotations

from tools.core import glb
from tools.core.pipeline import RunState, StageFailed
from tools.core.providers import StageContext, StageOutput

# Unity's Humanoid avatar maps bones by name (HumanBodyBones).
_UNITY_NAMES = {"Spine1": "Chest", "Spine2": "UpperChest"}  # "Spine" is already Unity's name

for _side in ("Left", "Right"):
    _UNITY_NAMES.update(
        {
            f"{_side}UpLeg": f"{_side}UpperLeg",
            f"{_side}Leg": f"{_side}LowerLeg",
            f"{_side}ToeBase": f"{_side}Toes",
            f"{_side}Arm": f"{_side}UpperArm",
            f"{_side}ForeArm": f"{_side}LowerArm",
        }
    )


def unity_bone_names(state: RunState, ctx: StageContext) -> StageOutput:
    """Rename the joints only: animations and weights point at them by index."""
    out = ctx.work_dir / "character.glb"
    renamed = glb.rename_nodes(ctx.inputs["mesh"], out, _UNITY_NAMES)
    if not renamed:
        raise StageFailed("no bone had a name to change: is this the SkinTokens rig?")
    return StageOutput({"mesh": out}, kinds={"mesh": "mesh.glb"}, metadata={"renamed": renamed})
