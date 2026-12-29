"""Clean up for a game engine: the `mesh.process` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import RIGGED
from tools.core.workflow.node_type import NodeType


TYPE = "mesh.process"


NODE = NodeType(
    "mesh.process",
    "blender-process",
    inputs={"mesh": "mesh"},
    outputs=RIGGED,
    params={
        "cleanup": str,
        "max_triangles": int,
        "target_height_m": float,
        "join": bool,
        "make_uvs": bool,
        "upright": bool,
        "texture_format": str,
        "max_texture_px": int,
    },
    defaults={
        "cleanup": "auto",
        "max_triangles": 20000,
        "join": True,
        "make_uvs": True,
        "upright": False,
        "texture_format": "keep",
        "max_texture_px": 2048,
    },
    title="Clean up for a game engine",
    marks="processed",
    timeout_s=1800,
    choices={"cleanup": ("auto", "rebuild", "quads", "decimate"), "texture_format": ("keep", "webp")},
)
