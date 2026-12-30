"""Take a palette from a picture: the `image.palette` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "image.palette"


NODE = NodeType(
    "image.palette.extract",
    "2d",
    inputs={"image": "image"},
    outputs={"palette": ("image", "palette")},
    params={"colours": int},
    defaults={"colours": 16},
    title="Take a palette from a picture",
    marks="processed",
)
