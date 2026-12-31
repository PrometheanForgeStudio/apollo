"""Take the texture maps: the `mesh.extract-textures` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "mesh.extract-textures"


NODE = NodeType(
    "mesh.extract-textures",
    "blender-mesh-tools",
    inputs={"mesh": "mesh"},
    outputs={**{m: ("image", m) for m in ("base_color", "roughness", "metallic", "normal", "ao")},
             "report": ("report", "report")},
    title="Take the texture maps",
    marks="processed",
    timeout_s=900,
)
