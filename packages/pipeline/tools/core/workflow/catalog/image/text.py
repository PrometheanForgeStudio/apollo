"""Write text as a picture: the `image.text` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "image.text"


NODE = NodeType(
    "image.text",
    "2d",
    outputs={"image": ("image", "image")},
    params={"text": str, "width": int, "padding": int, "size": int, "line_spacing": float,
            "background": str, "colour": str},
    defaults={"width": 512, "padding": 64, "size": 32, "line_spacing": 1.2, "background": "#ffffff",
              "colour": "#000000"},
    required=("text",),
    lines=("text",),
    title="Write text as a picture",
    marks="processed",
)
