"""Unity Humanoid bone names: the `rig.unity-names` node."""

from __future__ import annotations

from tools.core.pipelines.steps.unity_bone_names import unity_bone_names
from tools.core.workflow.node_type import NodeType


TYPE = "rig.unity-names"


NODE = NodeType(
    inputs={"mesh": "mesh"},
    outputs={"mesh": ("mesh", "mesh")},
    title="Unity Humanoid bone names",
    marks="processed",
    builtin=unity_bone_names,
)
