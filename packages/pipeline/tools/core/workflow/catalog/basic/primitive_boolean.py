"""ComfyUI's `PrimitiveBoolean`: the `basic.primitive-boolean` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "basic.primitive-boolean"


NODE = NodeType(
    outputs={"boolean": ("boolean", "boolean")},
    params={"value": bool},
    defaults={"value": False},
    title="PrimitiveBoolean",
    gates=("none",),
    value=lambda v: {"boolean": bool(v["value"])},
)
