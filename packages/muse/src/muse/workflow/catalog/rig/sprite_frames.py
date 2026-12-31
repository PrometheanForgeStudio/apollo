"""An animation as sprite frames: the `rig.sprite-frames` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "rig.sprite-frames"


NODE = NodeType(
    "mesh.sprite-frames",
    "blender-sprite-frames",
    inputs={"mesh": "mesh"},
    # A sheet of fewer than sixteen frames leaves the later ones empty.
    outputs={"sheet": ("image", "sheet"), **{f"frame_{n}": ("image", f"frame_{n}") for n in range(1, 17)}},
    params={"clip": str, "frames": int, "view": str, "size": int, "elevation": float},
    defaults={"clip": "", "frames": 8, "view": "right", "size": 256, "elevation": 0.0},
    choices={"view": ("front", "right", "back", "left")},
    limits={"frames": (2, 16), "size": (32, 1024), "elevation": (-89, 89)},
    title="Picture the motion as sprites",
    marks="processed",
    timeout_s=900,
    preview=True,
)
