"""Pictures out of a video: the `video.frames` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "video.frames"


NODE = NodeType(
    "video.frames",
    "ffmpeg-video",
    inputs={"video": "video"},
    outputs={"list": ("list", "list")},
    params={"fps": float, "start": float, "end": float, "width": int},
    defaults={"fps": 8.0, "start": 0.0, "end": -1.0, "width": 0},
    limits={"fps": (0.1, 60.0), "width": (0, 4096)},
    title="Take frames from a video",
    marks="processed",
    timeout_s=1800,
)
