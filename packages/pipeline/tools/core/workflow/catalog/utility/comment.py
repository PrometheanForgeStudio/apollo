"""A comment on the canvas, with its replies: the `utility.comment` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "utility.comment"


NODE = NodeType(
    title="Comment", gates=("none",),
    editor="note",
    params={"text": str, "replies": list, "resolved": bool},
    defaults={"text": "", "replies": [], "resolved": False},
    lines=("text",),
)
