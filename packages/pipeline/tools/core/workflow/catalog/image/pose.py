"""A person's pose in a picture: the `image.pose` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "image.pose"


NODE = NodeType(
    "image.pose",
    "mediapipe-pose",
    inputs={"image": "image"},
    outputs={"pose": ("image", "pose"), "points": ("json", "points")},
    title="Find the body pose",
    marks="processed",
    preview=True,
)
