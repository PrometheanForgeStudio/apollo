"""Export to the engine: the `engine.export` node."""

from __future__ import annotations

from apollo_games import engines
from hephaestus.workflow.node_type import NodeType


TYPE = "engine.export"


def expand(approval, inputs, params):
    """Import into the engine, check the import and package."""
    engine = engines.get(params.get("engine") or "godot")
    return engines.engine_tail_stages(
        engine,
        params,
        inputs["mesh"],
        timeout_s=900 if engine.id in ("godot", "unreal", "unity") else None,
        engine_marks="engine-verified",
        approval_before_package=approval == "before",
        extras={port: ref for port, ref in inputs.items() if port != "mesh"},
    )


NODE = NodeType(
    inputs={
        "mesh": "mesh",
        "lod1": "lod",
        "lod2": "lod",
        "lod3": "lod",
        "web": "web-mesh",
        "web_lod1": "web-mesh",
        "web_lod2": "web-mesh",
        "web_lod3": "web-mesh",
    },
    optional_inputs=("lod1", "lod2", "lod3", "web", "web_lod1", "web_lod2", "web_lod3"),
    gates=("none", "before"),
    slot="export",
    expand=expand,
    stage_ids=("engine-import", "engine-check", "package"),
)
