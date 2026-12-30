"""ComfyUI's `PrimitiveFloat`: the `basic.primitive-float` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "basic.primitive-float"


NODE = NodeType(
    outputs={"float": ("float", "float")},
    params={"value": float},
    defaults={"value": 0.0},
    title="PrimitiveFloat",
    gates=("none",),
    value=lambda v: {"float": float(v["value"])},
)
