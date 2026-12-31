"""Put pictures into one list: the `list.make` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType
from tools.core.workflow.catalog.shared import NUMBERED


TYPE = "list.make"


NODE = NodeType(
    "list.make",
    "2d",
    outputs={"list": ("list", "list")},
    many={"image_": ("image", NUMBERED)},
    title="Make a list",
    marks="processed",
)
