"""A video of a list of pictures: the `video.from-frames` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "video.from-frames"


NODE = NodeType(
    "video.from-frames",
    "ffmpeg-video",
    inputs={"list": "list"},
    outputs={"video": ("video", "video")},
    params={"fps": float},
    defaults={"fps": 8.0},
    limits={"fps": (0.1, 60.0)},
    title="Make a video of pictures",
    marks="processed",
    timeout_s=1800,
)
