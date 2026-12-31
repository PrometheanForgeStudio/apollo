"""Say something about the graph: the `utility.note` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "utility.note"


NODE = NodeType(
    params={"text": str},
    lines=("text",),
    title="Note",
    gates=("none",),
    editor="note",
)
