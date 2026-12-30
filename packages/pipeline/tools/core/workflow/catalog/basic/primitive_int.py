"""ComfyUI's `PrimitiveInt`: the `basic.primitive-int` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "basic.primitive-int"


NODE = NodeType(
    outputs={"int": ("int", "int")},
    params={"value": int},
    defaults={"value": 0},
    title="PrimitiveInt",
    gates=("none",),
    value=lambda v: {"int": int(v["value"])},
)
