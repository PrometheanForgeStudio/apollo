"""The stages of a new skin and of a spot fix."""

from __future__ import annotations

import random
from dataclasses import replace

from tools.core.pipeline import Stage
from tools.core.pipelines.builtin.views import picture_provider, pixel_match, wants_back
from tools.core.pipelines.steps.reuse_version import reuse_version
from tools.core.pipelines.steps.skin import skin_base, skin_rig
from tools.core.providers.birefnet import BirefNet
from tools.core.providers.spot_fix import parse_spots


def skin_stages(p: dict, stages: list[Stage], character: bool) -> list[Stage]:
    """A skin of an earlier version: its pictures repainted (each approved), Pixal3D painting the saved
    shape from them, and that paint baked onto the old UVs. Nothing is meshed or rigged again."""
    version = str(p["skin_version"]).strip()
    words = str(p.get("skin") or "").strip()
    if not words:
        raise ValueError('say what to change (skin), for example "make the skirt gold"')
    if not BirefNet().detect().installed:
        raise ValueError("skins need BiRefNet, to check the new picture still lines up with the model")
    seed = p.get("skin_seed")
    if seed in (None, ""):
        seed = random.randrange(2**31)
        p["skin_seed"] = seed
    back = wants_back(p)
    plan: list[Stage] = [
        Stage(
            "base",
            builtin=skin_base,
            title=f"Take the model of {version}",
            params={"version": version, "back": back},
            marks="generated",
        )
    ]
    pictures, originals = {}, {}
    for n, (side, ref) in enumerate((("front", "base:input"), ("back", "base:input_back"))[: 2 if back else 1]):
        plan += [
            Stage(
                f"skin-{side}",
                capability="image.recolour",
                provider=picture_provider(p),
                title=f"Repaint the {side} picture",
                inputs={"image": ref},
                marks="generated",
                params={"instruction": words, "side": side, "seed": int(seed) + n},
                timeout_s=1800,
                approval="after",
            ),
            Stage(
                f"{side}-cutout",
                capability="image.remove-background",
                provider="birefnet",
                title=f"Cut out the {side}",
                inputs={"image": f"skin-{side}:image"},
            ),
        ]
        key = "image" if side == "front" else "back"
        pictures[key] = f"{side}-cutout:image"
        originals["original" if side == "front" else "original_back"] = ref
    plan.append(
        Stage(
            "source",
            capability="mesh.repaint.shape",
            provider="pixal3d",
            title="Paint the saved shape",
            inputs={**pictures, **originals, "shape": "base:shape", "shape_info": "base:shape_info"},
            marks="generated",
        )
    )
    paint = pixel_match(p, "pixal3d", back)
    plan += paint
    plan.append(
        Stage(
            "process",
            capability="mesh.bake-paint",
            provider="blender-repaint",
            title="Bake the new paint",
            inputs={
                "mesh": "base:mesh",
                "report": "base:report",
                "paint": f"{paint[-1].id if paint else 'source'}:mesh",
            },
            marks="processed",
            timeout_s=1800,
        )
    )
    final = "process:mesh"
    if character:
        textures = {r: f"process:{r}" for r in ("colour", "orm")}
        plan.append(
            Stage(
                "rig",
                builtin=skin_rig,
                title="Put the paint on the rigged model",
                marks="processed",
                inputs={"final": "base:final", "report": "base:final_report", **textures},
            )
        )
        final = "rig:mesh"
    # From the validation on, the pipeline is the usual one, pointed at the skinned model.
    moved = {ref: final for ref in ("animate:mesh", "bone-names:mesh")}
    # A character's web copy is made just before it, of the model the package step also takes.
    for stage in stages[next(i for i, s in enumerate(stages) if s.id == "validate" or (character and s.id == "web")) :]:
        plan.append(
            replace(
                stage,
                inputs={k: moved.get(v, v) for k, v in stage.inputs.items()},
                params={k: moved.get(v, v) if isinstance(v, str) else v for k, v in stage.params.items()},
            )
        )
    return plan


def spot_fix_stages(p: dict, stages: list[Stage]) -> list[Stage]:
    """The same pipeline on an earlier version's mesh: everything up to processing is replaced by
    that mesh and the repairs, under the same stage ids so what follows is unchanged."""
    parse_spots(p.get("spots"))  # a bad mark fails before anything runs
    version = str(p.get("fix_version") or "").strip()
    after = stages[next(i for i, s in enumerate(stages) if s.id == "process") + 1 :]
    return [
        Stage(
            "source",
            builtin=reuse_version,
            title=f"Take the mesh of {version}",
            params={"version": version},
            marks="generated",
        ),
        Stage(
            "process",
            capability="mesh.patch-spot",
            provider="spot-fix",
            title="Spot fix",
            inputs={"mesh": "source:mesh", "report": "source:report", "views": "source:views"},
            params={"spots": p["spots"]},
            marks="processed",
            timeout_s=1800,
        ),
        *after,
    ]
