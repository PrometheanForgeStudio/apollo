"""Who or what recurs across pictures, said once: the `text.profile` node."""

from __future__ import annotations

from tools.core.pipeline import RunState
from tools.core.providers import StageContext, StageOutput
from tools.core.workflow.node_type import NodeType


TYPE = "text.profile"


def write(state: RunState, ctx: StageContext) -> StageOutput:
    p = ctx.params
    said = [f"{p['kind'].capitalize()}: {p['name']}".rstrip(": "), p["description"],
            f"Scene: {p['scene']}" if p["scene"] else ""]
    out = ctx.work_dir / "text.txt"
    out.write_text("\n".join(line.strip() for line in said if line.strip()), encoding="utf-8")
    return StageOutput({"text": out}, kinds={"text": "text.plain"})


NODE = NodeType(
    outputs={"text": ("text", "text")},
    params={"kind": str, "name": str, "description": str, "scene": str},
    defaults={"kind": "character", "name": "", "description": "", "scene": ""},
    choices={"kind": ("person", "pet", "character", "object")},
    title="Describe a recurring subject",
    builtin=write,
    gates=("none",),
    lines=("description", "scene"),
)
