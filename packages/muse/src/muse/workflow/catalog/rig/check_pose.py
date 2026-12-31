"""Say whether a character stands as a rig wants it: the `rig.check-pose` node."""

from __future__ import annotations

from muse.workflow.catalog.shared import RIGGED
from hephaestus.workflow.node_type import NodeType


TYPE = "rig.check-pose"


NODE = NodeType(
    "mesh.check-pose",
    "blender-mesh-tools",
    inputs={"mesh": "mesh"},
    outputs=RIGGED,
    title="Check the pose before rigging",
    marks="processed",
    timeout_s=900,
)
