"""Panels on a page with their captions: the `image.page` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "image.page"


NODE = NodeType(
    "image.page",
    "2d",
    inputs={"list": "list"},
    outputs={"image": ("image", "image"), "art": ("image", "art"), "lettering": ("image", "lettering"),
             "pdf": ("*", "pdf")},
    params={"columns": int, "width": int, "height": int, "gutter": int, "order": str, "captions": str, "speed_lines": str},
    defaults={"columns": 2, "width": 1400, "height": 2000, "gutter": 32, "order": "left-to-right", "captions": "", "speed_lines": ""},
    choices={"order": ("left-to-right", "right-to-left")},
    lines=("captions",),
    title="Lay out a comic page",
    marks="processed",
)
