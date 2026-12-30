"""Join texts made during a run: the `text.join` node."""

from __future__ import annotations

from tools.core.pipeline import RunState
from tools.core.providers import StageContext, StageOutput
from tools.core.workflow.catalog.shared import NUMBERED
from tools.core.workflow.node_type import NodeType


TYPE = "text.join"


def join(state: RunState, ctx: StageContext) -> StageOutput:
    ports = sorted((name for name in ctx.inputs if name.startswith("text_")),
                   key=lambda name: int(name.rsplit("_", 1)[1]))
    out = ctx.work_dir / "text.txt"
    texts = (ctx.inputs[name].read_text(encoding="utf-8").strip() for name in ports)
    out.write_text(ctx.params["delimiter"].join(texts), encoding="utf-8")
    return StageOutput({"text": out}, kinds={"text": "text.plain"})


NODE = NodeType(
    many={"text_": ("text", NUMBERED)},
    outputs={"text": ("text", "text")},
    params={"delimiter": str},
    defaults={"delimiter": "\n\n"},
    title="Join texts",
    builtin=join,
    gates=("none",),
)
