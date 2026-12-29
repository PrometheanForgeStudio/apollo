"""Split into props: the `mesh.split-props` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "mesh.split-props"


NODE = NodeType(
    "mesh.split-props",
    "blender-props",
    inputs={"mesh": "mesh"},
    outputs={"prop_01": ("sheet-prop", "prop_01"), "report": ("sheet-report", "report")},
    params={
        "max_triangles": int,
        "target_height_m": float,
        "lods": int,
        "max_texture_px": int,
        "upright": bool,
        "texture_format": str,
        "cleanup": str,
        "lod_bake": bool,
        "web_copy": bool,
    },
    defaults={
        "max_triangles": 5000,
        "target_height_m": None,
        "lods": 2,
        "max_texture_px": 2048,
        "upright": True,
        "texture_format": "keep",
        "cleanup": "auto",
        "lod_bake": True,
        "web_copy": False,
    },
    title="Split into props",
    marks="processed",
    timeout_s=3600,
    choices={"texture_format": ("keep", "webp"), "cleanup": ("auto", "rebuild", "quads", "decimate")},
)
