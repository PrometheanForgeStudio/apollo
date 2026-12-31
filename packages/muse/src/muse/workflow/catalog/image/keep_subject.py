"""A new size that keeps the subject whole: the `image.keep-subject` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "image.keep-subject"


NODE = NodeType(
    "image.keep-subject",
    "2d",
    inputs={"image": "image"},
    outputs={"image": ("image", "image")},
    # `margin` is the part of each side left free around the subject.
    params={"width": int, "height": int, "margin": float},
    defaults={"width": 512, "height": 512, "margin": 0.05},
    title="Resize around the subject",
    marks="processed",
)
