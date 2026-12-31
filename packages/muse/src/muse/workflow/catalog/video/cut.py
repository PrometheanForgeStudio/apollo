"""A shorter, faster or reversed video: the `video.cut` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "video.cut"


NODE = NodeType(
    "video.cut",
    "ffmpeg-video",
    inputs={"video": "video"},
    outputs={"video": ("video", "video")},
    params={"start": float, "end": float, "speed": float, "reverse": bool},
    defaults={"start": 0.0, "end": -1.0, "speed": 1.0, "reverse": False},
    limits={"speed": (0.1, 10.0)},
    title="Trim a video",
    marks="processed",
    timeout_s=1800,
)
