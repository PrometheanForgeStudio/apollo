"""Make new UVs: the `mesh.unwrap` node."""

from __future__ import annotations

from muse.workflow.catalog.shared import RIGGED
from hephaestus.workflow.node_type import NodeType


TYPE = "mesh.unwrap"


NODE = NodeType(
    "mesh.unwrap",
    "blender-mesh-tools",
    inputs={"mesh": "mesh"},
    outputs=RIGGED,
    title="Make new UVs (drops textures)",
    marks="processed",
    timeout_s=900,
)
