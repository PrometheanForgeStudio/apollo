"""Apply texture maps: the `mesh.apply-textures` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import RIGGED
from tools.core.workflow.node_type import NodeType


TYPE = "mesh.apply-textures"


NODE = NodeType(
    "mesh.apply-textures",
    "blender-mesh-tools",
    inputs={"mesh": "mesh", **{m: "image" for m in ("base_color", "roughness", "metallic", "normal", "ao")}},
    optional_inputs=("base_color", "roughness", "metallic", "normal", "ao"),
    outputs=RIGGED,
    params={"normal_convention": str},
    defaults={"normal_convention": "opengl"},
    choices={"normal_convention": ("opengl", "directx")},
    title="Apply texture maps",
    marks="processed",
    timeout_s=900,
)
