"""ComfyUI's `StringConcatenate`: the `basic.string-concatenate` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "basic.string-concatenate"


NODE = NodeType(
    outputs={"string": ("string", "string")},
    params={"string_a": str, "string_b": str, "delimiter": str},
    defaults={"string_a": "", "string_b": "", "delimiter": ""},
    title="StringConcatenate",
    gates=("none",),
    value=lambda v: {"string": v["delimiter"].join((v["string_a"], v["string_b"]))},
)
