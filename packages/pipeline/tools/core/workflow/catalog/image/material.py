"""Make the maps: the `image.material` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "image.material"


NODE = NodeType(
    "image.material",
    "2d",
    inputs={"image": "image"},
    outputs={
        "albedo": ("image", "albedo"),
        "height": ("image", "height"),
        "normal": ("image", "normal"),
        "roughness": ("image", "roughness"),
        "resource": ("resource", "resource"),
        "layout": ("material", "layout"),
    },
    params={"size": int, "seamless": bool, "normal_strength": float, "roughness": float, "metallic": float},
    defaults={"size": 1024, "seamless": True, "normal_strength": 1.0, "roughness": 0.8, "metallic": 0.0},
    title="Make the maps",
    marks="processed",
)
