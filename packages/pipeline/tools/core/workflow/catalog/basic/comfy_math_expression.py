"""ComfyUI's `ComfyMathExpression`, of the values a, b, c and d: the `basic.comfy-math-expression` node."""

from __future__ import annotations

from tools.core.values import calculate
from tools.core.workflow.node_type import NodeType


TYPE = "basic.comfy-math-expression"


def _work_out(values: dict) -> dict:
    result = calculate(values["expression"], {name: values[name] for name in "abcd"})
    return {"float": float(result), "int": int(result), "boolean": bool(result)}


NODE = NodeType(
    outputs={"float": ("float", "float"), "int": ("int", "int"), "boolean": ("boolean", "boolean")},
    params={"expression": str, "a": float, "b": float, "c": float, "d": float},
    defaults={"expression": "a + b", "a": 0.0, "b": 0.0, "c": 0.0, "d": 0.0},
    title="ComfyMathExpression",
    gates=("none",),
    value=_work_out,
)
