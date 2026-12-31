"""Load it in Godot: the `godot.load-resource` node."""

from __future__ import annotations

from hephaestus.workflow.node_type import NodeType


TYPE = "godot.load-resource"


NODE = NodeType(
    "engine.import-check.godot-resource",
    "godot-import",
    inputs={
        "resource": "resource",
        "atlas": "image",
        "albedo": "image",
        "height": "image",
        "normal": "image",
        "roughness": "image",
    },
    optional_inputs=("atlas", "albedo", "height", "normal", "roughness"),
    outputs={"report": ("godot-report", "report")},
    title="Load it in Godot",
    timeout_s=900,
    optional=True,
    engine_step=True,
)
