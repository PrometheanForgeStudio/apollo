"""A video at another size: the `video.resize` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "video.resize"


NODE = NodeType(
    "video.resize",
    "ffmpeg-video",
    inputs={"video": "video"},
    outputs={"video": ("video", "video")},
    params={"scale": float},
    defaults={"scale": 2.0},
    limits={"scale": (0.1, 4.0)},
    title="Resize a video",
    marks="processed",
    timeout_s=1800,
)
