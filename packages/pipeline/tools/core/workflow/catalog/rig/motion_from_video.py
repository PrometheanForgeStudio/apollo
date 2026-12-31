"""A person's movement in a video, as a motion: the `rig.motion-from-video` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "rig.motion-from-video"


NODE = NodeType(
    "video.motion",
    "mediapipe-pose",
    inputs={"video": "video"},
    outputs={"motion": ("motion", "motion")},
    title="Take the motion from a video",
    marks="processed",
    timeout_s=1800,
)
