"""A sharper face in every frame: the `video.refine-faces` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "video.refine-faces"


NODE = NodeType(
    "video.refine-faces",
    "gfpgan",
    inputs={"video": "video"},
    outputs={"video": ("video", "video")},
    params={"amount": float, "fps": float},
    defaults={"amount": 0.8, "fps": 24.0},
    limits={"amount": (0.0, 1.0), "fps": (1.0, 60.0)},
    title="Sharpen a face in a video",
    marks="generated",
    timeout_s=7200,
)
