"""The `change-3d` and `create-3d` pipelines."""

from __future__ import annotations

from tools.core import engines
from tools.core.pipeline import ParamSpec, Pipeline, Stage
from tools.core.pipelines.params import positive_number, required
from tools.core.pipelines.steps.change import SCRIPT_LIMIT, change_base, change_script, keep_rig
from tools.core.pipelines.steps.validate_prop import validate_prop


def _change_stages(p: dict, create: bool = False) -> list[Stage]:
    version = None if create else required(p, "change_version", "the version to change")
    script = str(p.get("script") or "")
    if not script.strip() or len(script) > SCRIPT_LIMIT:
        raise ValueError(f"give a Blender script of at most {SCRIPT_LIMIT} characters (script)")
    budget = positive_number(p, "max_triangles", 20000, whole=True)
    texture = positive_number(p, "max_texture_px", 2048, whole=True)
    engine = engines.get(p.get("engine") or "godot")
    taken = (
        []
        if create
        else [
            Stage(
                "base",
                builtin=change_base,
                title=f"Take the model of {version}",
                params={"version": version},
                marks="generated",
            )
        ]
    )
    kept = (
        []
        if create
        else [
            Stage(
                "keep-rig",
                builtin=keep_rig,
                title="Bones and motions are still there",
                inputs={"before": "base:mesh", "after": "change:mesh"},
            )
        ]
    )
    textures = str(p.get("textures") or "")
    return [
        *taken,
        Stage(
            "script",
            builtin=change_script,
            title="Save the change script",
            params={"script": script},
            marks="generated",
        ),
        Stage(
            "change",
            capability="mesh.script",
            provider="blender-script",
            title="Run the change script",
            inputs={**({} if create else {"mesh": "base:mesh"}), "script": "script:script"},
            params={"textures": textures},
            marks="processed",
            approval="before",
            timeout_s=900,
        ),
        *kept,
        Stage(
            "validate",
            builtin=validate_prop,
            title="Validate (prop-3d profile)",
            marks="validated",
            inputs={"mesh": "change:mesh"},
            params={"max_triangles": budget, "target_height_m": None, "max_texture_px": texture},
            approval="after",
        ),
        Stage(
            "preview",
            capability="render.preview.png",
            provider="blender-thumbnail",
            title="Preview thumbnail",
            inputs={"mesh": "change:mesh"},
            params={"size": 512},
            timeout_s=600,
            optional=True,
        ),
        *engines.engine_tail_stages(
            engine,
            p,
            "change:mesh",
            timeout_s=900 if engine.id in ("godot", "unreal", "unity") else None,
            engine_marks="engine-verified",
            approval_before_package=True,
        ),
    ]


CHANGE_3D = Pipeline(
    id="change-3d",
    title="Change a model",
    category="prop",
    description="Change an earlier version with a Blender script. The script waits for a person to read and "
    "approve it, and the result is a new version.",
    params=[
        ParamSpec("change_version", "Version to change", "text", None, required=True, help="e.g. v0001"),
        ParamSpec(
            "script",
            "Blender script",
            "textarea",
            None,
            required=True,
            help="Python run in Blender with the model loaded (bpy and common imported; take objects from "
            "common.mesh_objects(), not by name). It runs with your account's rights.",
        ),
        ParamSpec(
            "textures",
            "Poly Haven textures",
            "text",
            None,
            help="e.g. wood_planks:1k,rusty_metal:2k. CC0, downloaded after the script is approved; "
            "the script reads their paths from TEXTURES",
        ),
        ParamSpec("notes", "Notes it answers", "text", None, help="e.g. n1,n2"),
        ParamSpec("engine", "Engine", "choice", "godot", ["godot", "unreal", "unity", "generic"]),
        ParamSpec("max_triangles", "Triangle budget", "number", 20000),
        ParamSpec("max_texture_px", "Largest texture (px)", "number", 2048),
    ],
    build=_change_stages,
    main_artifact="change:mesh",
)

CREATE_3D = Pipeline(
    id="create-3d",
    title="Model from a script",
    category="prop",
    description="Build a new model with a Blender script. The script waits for a person to read and approve it.",
    params=[p for p in CHANGE_3D.params if p.name not in ("change_version", "notes")],
    build=lambda p: _change_stages(p, create=True),
    main_artifact="change:mesh",
)
