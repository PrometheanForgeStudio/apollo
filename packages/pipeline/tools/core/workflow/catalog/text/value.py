"""Write some text to pass on: the `text.value` node."""

from __future__ import annotations

from tools.core.pipeline import RunState
from tools.core.providers import StageContext, StageOutput
from tools.core.workflow.node_type import NodeType


TYPE = "text.value"


def write(state: RunState, ctx: StageContext) -> StageOutput:
    out = ctx.work_dir / "text.txt"
    out.write_text(ctx.params["text"], encoding="utf-8")
    return StageOutput({"text": out}, kinds={"text": "text.plain"})


NODE = NodeType(
    outputs={"text": ("text", "text")},
    params={"text": str},
    required=("text",),
    title="Text",
    builtin=write,
    gates=("none",),
    lines=("text",),
)
