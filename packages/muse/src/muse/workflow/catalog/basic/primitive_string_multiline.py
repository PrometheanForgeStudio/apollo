"""ComfyUI's `PrimitiveStringMultiline`: the `basic.primitive-string-multiline` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "basic.primitive-string-multiline"


NODE = NodeType(
    outputs={"string": ("string", "string")},
    params={"value": str},
    defaults={"value": ""},
    title="PrimitiveStringMultiline",
    gates=("none",),
    lines=("value",),
    value=lambda v: {"string": str(v["value"])},
)
