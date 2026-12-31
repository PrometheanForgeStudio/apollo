"""One list after another: the `list.join` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType
from tools.core.workflow.catalog.shared import NUMBERED


TYPE = "list.join"


NODE = NodeType(
    "list.join",
    "2d",
    outputs={"list": ("list", "list")},
    many={"list_": ("list", NUMBERED)},
    title="Join lists",
    marks="processed",
)
