"""The `animate-3d` pipeline, and the motion stages characters share with it."""

from __future__ import annotations

from tools.core import engines
from tools.core.pipeline import ParamSpec, Pipeline, Stage
from tools.core.pipelines.builtin.motion import MOTION_PARAMS, animate_stage, chosen_motions, text_stage
from tools.core.pipelines.params import positive_number, required, is_yes
from tools.core.pipelines.steps.bind_parts import bind_parts
from tools.core.pipelines.steps.rigged_version import rigged_version
from tools.core.pipelines.steps.validate_character import validate_character
from tools.core.pipelines.web import web_copy, web_stage
from tools.core.providers import kiln_rig


def _animate_3d_stages(p: dict) -> list[Stage]:
    """animate-3d: motions for a model that already has a rig. Nothing is meshed or rigged again."""
    version = required(p, "from_version", "the rigged version to animate")
    body = p.get("body") or "humanoid"
    if body not in ("humanoid", "quadruped"):
        raise ValueError(f"body must be humanoid or quadruped, not {body!r}")
    animal = body == "quadruped"
    prompts = kiln_rig.prompts_of(p.get("text_motions"))
    if prompts and str(p.get("motions") or "").strip():
        raise ValueError(
            "preset motions and text_motions make separate versions: UniMate re-poses the rig, so "
            "give one of them per run"
        )
    motions = chosen_motions(p, animal)
    if not motions and not prompts:
        raise ValueError("name the motions, or describe them (text_motions)")
    stages = [
        Stage(
            "base",
            builtin=rigged_version,
            title=f"Take the rig of {version}",
            params={"version": version, "rigged": body},
            marks="generated",
        ),
        Stage(
            "bind",
            builtin=bind_parts,
            title="Fold loose parts into the skin",
            inputs={"mesh": "base:mesh"},
            marks="processed",
        ),
        animate_stage(p, "bind:mesh", motions, animal) if motions else text_stage(p, "bind:mesh", prompts),
    ]
    final = "animate:mesh"
    if is_yes(p, "web_copy", "no"):
        stages.append(web_stage({"mesh": final}))
    stages += [
        Stage(
            "validate",
            builtin=validate_character,
            title="Validate (character-3d profile)",
            marks="validated",
            inputs={"mesh": final},
            params={
                "max_triangles": positive_number(p, "max_triangles", None, whole=True),
                "max_texture_px": positive_number(p, "max_texture_px", 2048, whole=True),
            },
            approval="after",
        ),
        Stage(
            "preview",
            capability="render.preview.png",
            provider="blender-thumbnail",
            title="Preview thumbnail",
            inputs={"mesh": final},
            params={"size": 512},
            timeout_s=600,
            optional=True,
        ),
    ]
    engine = engines.get(p.get("engine") or "godot")
    return stages + engines.engine_tail_stages(
        engine,
        p,
        final,
        timeout_s=900 if engine.id in ("godot", "unreal", "unity") else None,
        engine_marks="engine-verified",
        approval_before_package=True,
        extras=web_copy(stages),
    )


ANIMATE_3D = Pipeline(
    id="animate-3d",
    title="Animate a rigged model",
    category="character",
    description="Motions for a model that already has a rig: preset clips, four-legged walk and idle, or a "
    "described motion with UniMate (non-commercial). Loose parts are folded into the skin first.",
    params=[
        ParamSpec("from_version", "Rigged version", "text", None, required=True),
        ParamSpec("body", "Body", "choice", "humanoid", ["humanoid", "quadruped"]),
        ParamSpec(
            "motions",
            "Preset motions",
            "text",
            None,
            help="comma separated: " + ", ".join(sorted(kiln_rig.catalogue())) + "; a quadruped: idle, walk",
        ),
        *MOTION_PARAMS,
        ParamSpec(
            "text_motions",
            "Described motions",
            "textarea",
            None,
            help="one per line, e.g. An object waves. Needs UniMate; not together with preset motions",
        ),
        ParamSpec("text_reps", "Samples per description", "number", 4),
        ParamSpec("text_take", "Sample to keep", "number", 1, help="when not looping"),
        ParamSpec("text_seed", "Seed", "number", None),
        ParamSpec("text_cfg", "Prompt adherence", "number", None, help="UniMate's cfg, 3 by default"),
        ParamSpec("text_loop", "Loop the described motion", "choice", "yes", ["yes", "no"]),
        ParamSpec(
            "text_annotation",
            "Joint labels (JSON)",
            "textarea",
            None,
            help="a reviewed annotation.json, when UniMate read the joints wrong",
        ),
        ParamSpec(
            "force",
            "Run on four legs",
            "choice",
            "no",
            ["no", "yes"],
            help="UniMate was measured unusable for quadruped walking",
        ),
        ParamSpec("web_copy", "Compressed web copy", "choice", "no", ["no", "yes"]),
        ParamSpec("engine", "Engine", "choice", "godot", ["godot", "unreal", "unity", "generic"]),
    ],
    build=_animate_3d_stages,
    main_artifact="animate:mesh",
    follow_validate=True,
)
