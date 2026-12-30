"""Run a ComfyUI workflow: the `comfy.run` node."""

from __future__ import annotations

from tools.core import comfy
from tools.core.workflow.node_type import NodeType


TYPE = "comfy.run"
PICTURES = ("image_1", "image_2", "image_3", "image_4")
_TEXT = ("workflow", "prompt", "prompt_to", "negative", "negative_to", "seed_to", "images_to",
         "settings", "output")


def _configure(nid: str, values: dict, inputs: dict, params: dict, title: str) -> tuple:
    """The file a run uses is the one approved now: its hash goes with the stage."""
    workflow = comfy.usable(str(values.get("workflow") or ""))
    return {**values, "hash": workflow.hash}, title, None


NODE = NodeType(
    "comfy.run",
    "comfyui",
    inputs={port: "image" for port in PICTURES},
    optional_inputs=PICTURES,
    outputs={"image": ("image", "image")},
    params={**{name: str for name in _TEXT}, "seed": int},
    defaults={name: "" for name in _TEXT if name != "workflow"},
    required=("workflow",),
    title="Run a ComfyUI workflow",
    marks="generated",
    timeout_s=3600,
    lines=("prompt", "negative", "settings"),
    configure=_configure,
    offers=lambda: {"workflow": tuple(comfy.WORKFLOWS)},
)
