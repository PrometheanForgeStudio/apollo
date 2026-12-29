"""Levels of detail: the `mesh.lod` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "mesh.lod"


NODE = NodeType(
    "mesh.lod",
    "blender-lod",
    inputs={"mesh": "mesh"},
    outputs={"lod1": ("lod", "lod1"), "lod2": ("lod", "lod2"), "lod3": ("lod", "lod3")},
    params={"levels": int, "bake": bool, "max_texture_px": int},
    defaults={"levels": 2, "bake": True, "max_texture_px": 2048},
    title="Levels of detail",
    timeout_s=1800,
    own_id="lods",
)
