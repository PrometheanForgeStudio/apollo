"""Pad one picture into an atlas: the `image.pad_atlas` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "image.pad-atlas"


# The `2d` provider places one picture; `image.tiles` is what gathers several.
NODE = NodeType(
    "image.pack.atlas",
    "2d",
    inputs={"frames": "image"},
    outputs={"atlas": ("image", "atlas"), "manifest": ("json", "manifest")},
    title="Pad into an atlas",
    marks="processed",
)
