"""One region of a video: the `video.crop` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "video.crop"


NODE = NodeType(
    "video.crop",
    "ffmpeg-video",
    inputs={"video": "video"},
    outputs={"video": ("video", "video")},
    params={"box": str},
    defaults={"box": "0.25 0.25 0.75 0.75"},
    title="Keep a region of a video",
    marks="processed",
    timeout_s=1800,
)
