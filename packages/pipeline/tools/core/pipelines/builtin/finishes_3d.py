"""The `finishes-3d` pipeline."""

from __future__ import annotations

import json

from tools.core import engines
from tools.core.pipeline import ParamSpec, Pipeline, Stage
from tools.core.pipelines.builtin.copy_3d import report_stages
from tools.core.pipelines.params import ENGINE, required
from tools.core.pipelines.steps.change import change_base
from tools.core.pipelines.steps.copy_model import finish_model


def _finish_stages(p: dict) -> list[Stage]:
    version = required(p, "change_version", "the version to add finishes to")
    wanted = p.get("finishes")
    if not wanted:
        raise ValueError("choose the finishes (finishes)")
    if not isinstance(wanted, str):  # the command line reads JSON values itself
        wanted = json.dumps(wanted)
    engine = engines.get(p.get("engine") or "godot")
    return [
        Stage(
            "base",
            builtin=change_base,
            title=f"Take the model of {version}",
            params={"version": version},
            marks="generated",
        ),
        Stage(
            "finishes",
            builtin=finish_model,
            title="Add the finishes",
            inputs={"mesh": "base:mesh"},
            params={"finishes": wanted},
            marks="processed",
        ),
        *report_stages(p, "finishes:mesh"),
        *engines.engine_tail_stages(engine, p, "finishes:mesh", engine_marks="engine-verified"),
    ]


FINISHES_3D = Pipeline(
    id="finishes-3d",
    title="Add finishes",
    category="prop",
    description="Colour variants inside one GLB (KHR_materials_variants). No script runs.",
    params=[
        ParamSpec("change_version", "Version", "text", None, required=True),
        ParamSpec(
            "finishes",
            "Finishes (JSON)",
            "textarea",
            None,
            required=True,
            help='[{"name": "Red", "materials": {"Paint": [0.8, 0.1, 0.1]}}]',
        ),
        ENGINE,
    ],
    build=_finish_stages,
    main_artifact="finishes:mesh",
)
