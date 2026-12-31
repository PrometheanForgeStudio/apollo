"""Prompts for a set of camera shots: the `text.shots` node."""

from __future__ import annotations

from hephaestus.pipeline import RunState
from hephaestus.providers import StageContext, StageOutput
from hephaestus.workflow.node_type import NodeType


TYPE = "text.shots"

SHOTS = {
    "storyboard": ("wide shot", "medium shot", "close-up", "close detail shot"),
    "multi-camera": ("front view", "view from the left", "view from the right", "high angle view from above"),
    "face-sheet": ("face, front view", "face, seen from the left", "face, seen from the right",
                   "face, three-quarter view"),
    "product-sheet": ("front view", "side view", "back view", "three-quarter view"),
}


def write(state: RunState, ctx: StageContext) -> StageOutput:
    subject = " ".join(str(ctx.params["subject"]).split())
    made = {}
    for n, shot in enumerate(SHOTS[ctx.params["preset"]], 1):
        made[f"shot_{n}"] = ctx.work_dir / f"shot_{n}.txt"
        made[f"shot_{n}"].write_text(f"{subject}, {shot}" if subject else shot, encoding="utf-8")
    return StageOutput(made, kinds={name: "text.plain" for name in made})


NODE = NodeType(
    outputs={f"shot_{n}": ("text", f"shot_{n}") for n in range(1, 5)},
    params={"preset": str, "subject": str},
    defaults={"preset": "storyboard", "subject": ""},
    choices={"preset": tuple(SHOTS)},
    title="Camera shot prompts",
    builtin=write,
    gates=("none",),
    lines=("subject",),
)
