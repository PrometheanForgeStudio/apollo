"""The `prop-3d-from-brief` pipeline."""

from __future__ import annotations

import random

from tools.core.pipeline import ParamSpec, Pipeline, Stage
from tools.core.pipelines.builtin.prop_3d import prop3d_tail_stages
from tools.core.pipelines.builtin.views import back_stages, picture_provider, pixel_match, side_stages
from tools.core.pipelines.params import positive_number
from tools.core.pixal3d_setup import MANIFEST, mv_models_dir
from tools.core.providers.pixal3d import Pixal3D
from tools.core.storage import slug


def _prop3d_from_brief_stages(p: dict) -> list[Stage]:
    """brief -> concept image -> cutout -> front, back and side views -> mesh -> prop-3d tail.

    The concept may show the subject from any angle, so it never shapes a mesh of several views: a
    straight front view is drawn from it, and the other views from that front.

    A person approves the concept, then the views, before the mesh is made from them. hf-trellis
    takes one picture, so it has no views and only the concept is approved."""
    name = slug(p.get("name") or "prop").replace("-", "_")
    seed = p.get("seed")
    if seed is None:
        seed = random.randrange(2**31)
        p["seed"] = seed
    seed = int(seed)
    qwen = picture_provider(p, False) == "qwen-image"
    width = positive_number(p, "image_width", 768 if qwen else 512, whole=True)
    height = positive_number(p, "image_height", 768 if qwen else 512, whole=True)
    steps = positive_number(p, "image_steps", 8 if qwen else 4, whole=True)
    views = p.get("views") or "draw"
    if views not in ("draw", "none"):
        raise ValueError(f"views must be draw or none, not {views!r}")
    provider = p.get("provider.source") or "pixal3d"
    views = views if provider == "pixal3d" else "none"
    if views == "draw" and Pixal3D().detect().installed and not (mv_models_dir() / MANIFEST).is_file():
        raise ValueError(
            "drawing the back and sides needs Pixal3D's front + back weights: run "
            "python -m tools.core.pixal3d_setup --multiview, or set views=none"
        )
    # Recorded, so a later skin or fix of this version knows which pictures made it.
    p["back_view"] = p["side_view"] = views
    stages: list[Stage] = [
        Stage(
            "concept",
            capability="image.generate",
            provider=picture_provider(p, False),
            title="Concept image from brief",
            params={"prompt": p.get("brief") or name, "seed": seed, "width": width, "height": height, "steps": steps},
            marks="generated",
            approval="after",
            timeout_s=1800,
        ),
        Stage(
            "cutout",
            capability="image.remove-background",
            provider="birefnet",
            title="Remove the background",
            inputs={"image": "concept:image"},
        ),
    ]
    pictures = {"image": "cutout:image"}
    back = views == "draw"
    if back:
        stages += [
            Stage(
                "front",
                capability="image.draw-front",
                provider=picture_provider(p),
                title="Draw the front",
                params={"seed": seed},
                inputs={"image": "cutout:image"},
                marks="generated",
                timeout_s=1800,
            ),
            Stage(
                "front-cutout",
                capability="image.remove-background",
                provider="birefnet",
                title="Cut out the front",
                inputs={"image": "front:image"},
            ),
        ]
        sides, wired = side_stages(p, seed, "front-cutout:image")
        stages += back_stages(p, seed, "front-cutout:image") + sides
        pictures |= {"image": "front-cutout:image", "back": "back-cutout:image", **wired}
    stages.append(
        Stage(
            "source",
            capability="mesh.generate.from-views" if back else "mesh.generate.from-image",
            provider="pixal3d",
            title="Make the mesh",
            inputs=pictures,
            marks="generated",
            approval="before" if back else None,
        )
    )
    paint = pixel_match(p, provider, back)
    stages += paint
    stages += prop3d_tail_stages(p, mesh_name="mesh", start_from="pixel-match" if paint else "source", generated=True)
    return stages


PROP_3D_FROM_BRIEF = Pipeline(
    id="prop-3d-from-brief",
    title="3D prop from brief",
    category="prop",
    description="A prop from nothing but a brief: generate a concept image with MFLUX FLUX.2 Klein, "
    "remove the background with BiRefNet, then build and package it through prop-3d.",
    params=[
        ParamSpec(
            "picture_model",
            "Picture model",
            "choice",
            "flux",
            ["flux", "qwen", "hf"],
            help="draws the pictures: FLUX.2 Klein, or Qwen-Image (approve its licence warning first), "
            "or hf: FLUX.1-schnell on a public Hugging Face Space, which is sent your brief",
        ),
        ParamSpec("seed", "Seed", "number", 1),
        ParamSpec("image_width", "Concept width (px)", "number", 512),
        ParamSpec("image_height", "Concept height (px)", "number", 512),
        ParamSpec(
            "provider.source",
            "Image-to-3D provider",
            "choice",
            "pixal3d",
            ["pixal3d", "hf-trellis"],
            help="Pixal3D runs on this machine; hf-trellis is TRELLIS on a public Hugging Face Space, "
            "which is sent the picture",
        ),
        ParamSpec(
            "views",
            "Back and sides",
            "choice",
            "draw",
            ["draw", "none"],
            help="draw: the front is drawn from the concept, then the back and right side from the front "
            "(left mirrors right), you approve them, and they shape the mesh (Pixal3D only; skins cannot repaint such a model) · "
            "none: the mesh is made from the concept alone",
        ),
        ParamSpec("image_steps", "Concept steps", "number", None, help="empty: 4 for FLUX, 8 for Qwen-Image"),
        ParamSpec(
            "upright",
            "Stand it upright",
            "choice",
            "auto",
            ["auto", "yes", "no"],
            help="auto: the generated model is straightened",
        ),
        ParamSpec("target_height_m", "Height (m)", "number", 1.0, help="scaled to this; leave empty to keep"),
        ParamSpec(
            "max_triangles",
            "Triangle budget",
            "number",
            None,
            help="empty: the most for the asset's detail tier, else 20,000",
        ),
        ParamSpec(
            "cleanup",
            "Reduce by",
            "choice",
            "auto",
            ["auto", "rebuild", "quads", "decimate"],
            help="auto: rebuild only a heavy, broken mesh · rebuild: a new sealed surface with baked "
            "textures · quads: the same with quad topology · decimate: collapse edges only",
        ),
        ParamSpec(
            "web_copy",
            "Compressed web copy",
            "choice",
            "no",
            ["no", "yes"],
            help="also write .web.glb files with gltfpack (meshopt; needs a loader that reads it)",
        ),
        ParamSpec(
            "texture_format",
            "Texture format",
            "choice",
            "keep",
            ["keep", "webp"],
            help="webp: smaller files; Godot reads it, check other engines",
        ),
        ParamSpec("max_texture_px", "Max texture size (px)", "number", 2048),
        ParamSpec(
            "lod_bake",
            "Bake detail into lower levels",
            "choice",
            "yes",
            ["yes", "no"],
            help="give each level its own textures and a normal map, so it keeps the relief it lost",
        ),
        ParamSpec(
            "lods",
            "Levels of detail",
            "choice",
            "0",
            ["0", "1", "2", "3"],
            help="lighter copies with 1/2, 1/4 and 1/8 of the triangles, packaged beside the model",
        ),
    ],
    build=_prop3d_from_brief_stages,
    main_artifact="process:mesh",
)
