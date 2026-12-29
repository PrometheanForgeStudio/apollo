"""The `copy-3d` pipeline."""

from __future__ import annotations

from tools.core import engines
from tools.core.pipeline import ParamSpec, Pipeline, Stage
from tools.core.pipelines.params import ENGINE, positive_number
from tools.core.pipelines.steps.change import keep_rig
from tools.core.pipelines.steps.copy_model import copy_model
from tools.core.pipelines.steps.validate_prop import validate_prop


def report_stages(p: dict, mesh: str) -> list[Stage]:
    """What is known about a model that was brought in or recoloured: checks that stop nothing, and
    a thumbnail."""
    return [
        Stage(
            "validate",
            builtin=validate_prop,
            title="Check the model",
            marks="validated",
            inputs={"mesh": mesh},
            params={
                "report_only": True,
                "max_triangles": positive_number(p, "max_triangles", None, whole=True),
                "max_texture_px": positive_number(p, "max_texture_px", 2048, whole=True),
            },
        ),
        Stage(
            "preview",
            capability="render.preview.png",
            provider="blender-thumbnail",
            title="Preview thumbnail",
            inputs={"mesh": mesh},
            params={"size": 512},
            timeout_s=600,
            optional=True,
        ),
    ]


def _copy_stages(p: dict) -> list[Stage]:
    params = {k: p[k] for k in ("path", "from_asset", "from_version", "base_version") if p.get(k)}
    if not params.get("path") and not (params.get("from_asset") and params.get("from_version")):
        raise ValueError("give a model file (path), or an asset and version to copy")
    engine = engines.get(p.get("engine") or "godot")
    kept = (
        [
            Stage(
                "keep-rig",
                builtin=keep_rig,
                title="Bones and motions are still there",
                inputs={"before": "source:before", "after": "source:mesh"},
            )
        ]
        if params.get("base_version")
        else []
    )
    return [
        Stage("source", builtin=copy_model, title="Copy the model", params=params, marks="generated"),
        *kept,
        *report_stages(p, "source:mesh"),
        *engines.engine_tail_stages(engine, p, "source:mesh", engine_marks="engine-verified"),
    ]


COPY_3D = Pipeline(
    id="copy-3d",
    title="Bring in a model",
    category="prop",
    description="An existing model file (GLB, glTF, FBX, OBJ, STL, blend), or a copy of another asset's version, as it is.",
    params=[
        ParamSpec("path", "Model file", "file", None),
        ParamSpec("from_asset", "From asset", "text", None),
        ParamSpec("from_version", "From version", "text", None),
        ENGINE,
    ],
    build=_copy_stages,
    main_artifact="source:mesh",
)
