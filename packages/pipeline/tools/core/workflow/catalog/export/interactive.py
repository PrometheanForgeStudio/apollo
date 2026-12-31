"""A web page that shows the model: the `export.interactive` node."""

from __future__ import annotations

from tools.core import viewer
from tools.core.pipeline import RunState
from tools.core.providers import StageContext, StageOutput
from tools.core.workflow.node_type import NodeType


TYPE = "export.interactive"


def write(state: RunState, ctx: StageContext) -> StageOutput:
    out = ctx.work_dir / "model.html"
    out.write_text(viewer.page(ctx.inputs["mesh"], str(ctx.params["name"] or "Model")), encoding="utf-8")
    return StageOutput({"file": out}, kinds={"file": "file"})


NODE = NodeType(
    inputs={"mesh": "mesh"},
    outputs={"file": ("*", "file")},
    params={"name": str},
    defaults={"name": "Model"},
    title="Make an interactive page",
    marks="processed",
    builtin=write,
    gates=("none", "before"),
)
