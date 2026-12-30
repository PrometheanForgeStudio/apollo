"""Play a motion file on a rigged model: the `rig.apply-motion` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import RIGGED
from tools.core.workflow.node_type import NodeType


TYPE = "rig.apply-motion"


NODE = NodeType(
    "mesh.apply-motion",
    "blender-mesh-tools",
    inputs={"mesh": "mesh", "motion": "motion"},
    outputs=RIGGED,
    # `clip` picks one of the file's by name; `name` is what it is called on the model.
    params={"name": str, "clip": str},
    defaults={"name": "motion", "clip": ""},
    title="Play a motion file",
    marks="processed",
    timeout_s=1800,
)
