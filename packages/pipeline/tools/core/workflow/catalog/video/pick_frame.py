"""One picture of a video: the `video.pick-frame` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "video.pick-frame"


NODE = NodeType(
    "video.pick-frame",
    "ffmpeg-video",
    inputs={"video": "video"},
    outputs={"image": ("image", "image")},
    params={"time": float},
    defaults={"time": 0.0},
    title="Pick a video frame",
    marks="processed",
    timeout_s=600,
)
