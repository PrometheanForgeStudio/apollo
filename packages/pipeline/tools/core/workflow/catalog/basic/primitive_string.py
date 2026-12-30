"""ComfyUI's `PrimitiveString`: the `basic.primitive-string` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "basic.primitive-string"


NODE = NodeType(
    outputs={"string": ("string", "string")},
    params={"value": str},
    defaults={"value": ""},
    title="PrimitiveString",
    gates=("none",),
    value=lambda v: {"string": str(v["value"])},
)
