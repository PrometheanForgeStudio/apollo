"""Bend a connection: the `utility.reroute` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "utility.reroute"


NODE = NodeType(
    inputs={"in": "*"},
    outputs={"out": ("*", "out")},
    title="Reroute",
    gates=("none",),
    editor="reroute",
)
