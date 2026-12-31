"""A video in a picture's colours: the `video.match-colour` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "video.match-colour"


NODE = NodeType(
    "video.match-colour",
    "ffmpeg-video",
    inputs={"video": "video", "image": "image"},
    outputs={"video": ("video", "video")},
    params={"fps": float},
    defaults={"fps": 24.0},
    title="Match a video's colours",
    marks="processed",
    timeout_s=3600,
)
