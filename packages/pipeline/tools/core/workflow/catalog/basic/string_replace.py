"""ComfyUI's `StringReplace`: the `basic.string-replace` node."""

from __future__ import annotations

from tools.core.workflow.node_type import NodeType


TYPE = "basic.string-replace"


NODE = NodeType(
    outputs={"string": ("string", "string")},
    params={"string": str, "find": str, "replace": str},
    defaults={"string": "", "find": "", "replace": ""},
    title="StringReplace",
    gates=("none",),
    value=lambda v: {"string": v["string"].replace(v["find"], v["replace"]) if v["find"] else v["string"]},
)
