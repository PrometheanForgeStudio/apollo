"""Join pictures: the `image.concat` node."""

from __future__ import annotations

from tools.core.workflow.catalog.shared import NUMBERED
from tools.core.workflow.node_type import NodeType


TYPE = "image.concat"


NODE = NodeType(
    "image.concat",
    "2d",
    outputs={"image": ("image", "image")},
    params={"direction": str, "gap": int},
    defaults={"direction": "horizontal", "gap": 0},
    choices={"direction": ("horizontal", "vertical")},
    many={"image_": ("image", NUMBERED)},
    title="Join pictures",
    marks="processed",
)
