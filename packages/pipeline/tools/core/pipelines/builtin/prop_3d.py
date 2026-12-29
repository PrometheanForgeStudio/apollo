"""The `prop-3d` pipeline."""

from __future__ import annotations

import random

from tools.core import engines
from tools.core.pipeline import ParamSpec, Pipeline, Stage
from tools.core.pipelines.builtin.skins import skin_stages, spot_fix_stages
from tools.core.pipelines.builtin.views import (
    back_stages,
    brush_stages,
    brush_strokes,
    picture_note,
    pixel_match,
    side_stages,
    wants_back,
    wants_sides,
)
from tools.core.pipelines.params import (
    SOURCES,
    cleanup,
    lod_count,
    lod_params,
    positive_number,
    required,
    texture_format,
    upright,
    is_yes,
)
from tools.core.pipelines.steps.validate_prop import validate_prop
from tools.core.pipelines.web import web_stage
from tools.core.providers.birefnet import BirefNet
from tools.core.providers.blender import RECIPES
from tools.core.storage import slug


def prop3d_tail_stages(
    p: dict, mesh_name: str = "mesh", start_from: str = "source", generated: bool = False
) -> list[Stage]:
    """The shared prop-3d tail: inspect, process, validate, preview, engine check, package.

    The engine (Godot / Unreal / Generic) comes from the run params and selects
    the import check, verdict and package stage. `validate` waits for human
    approval of its report before the engine check; `package` waits for
    approval before the asset is exported.
    """
    height = positive_number(p, "target_height_m", None)
    budget = positive_number(p, "max_triangles", 20000, whole=True)
    engine = engines.get(p.get("engine") or "godot")
    stages: list[Stage] = [
        Stage(
            "inspect-raw",
            capability="mesh.inspect",
            provider="gltf-inspect",
            title="Measure the raw mesh",
            inputs={"mesh": f"{start_from}:{mesh_name}"},
            timeout_s=300,
        ),
        Stage(
            "process",
            capability="mesh.process",
            provider="blender-process",
            title="Clean up for a game engine",
            inputs={"mesh": f"{start_from}:{mesh_name}"},
            marks="processed",
            timeout_s=1800,
            params={
                "cleanup": cleanup(p),
                "max_triangles": budget,
                "target_height_m": height,
                "join": True,
                "make_uvs": True,
                "upright": upright(p, generated),
                "texture_format": texture_format(p),
                "max_texture_px": positive_number(p, "max_texture_px", 2048, whole=True),
            },
        ),
        Stage(
            "validate",
            builtin=validate_prop,
            title="Validate (prop-3d profile)",
            marks="validated",
            inputs={"mesh": "process:mesh", "processing": "process:report"},
            params={
                "max_triangles": budget,
                "target_height_m": height,
                "max_texture_px": positive_number(p, "max_texture_px", 2048, whole=True),
            },
            approval="after",
        ),
        Stage(
            "preview",
            capability="render.preview.png",
            provider="blender-thumbnail",
            title="Preview thumbnail",
            inputs={"mesh": "process:mesh"},
            params={"size": 512},
            timeout_s=600,
            optional=True,
        ),
    ]
    lods = lod_count(p)
    packed = {f"lod{n}": f"lods:lod{n}" for n in range(1, lods + 1)}
    if is_yes(p, "web_copy", "no"):
        packed |= {"web": "web:mesh", **{f"web_lod{n}": f"web:lod{n}" for n in range(1, lods + 1)}}
    if lods:
        stages.append(
            Stage(
                "lods",
                capability="mesh.lod",
                provider="blender-lod",
                title="Levels of detail",
                inputs={"mesh": "process:mesh"},
                params=lod_params(p, lods),
                timeout_s=1800,
            )
        )
    if is_yes(p, "web_copy", "no"):
        stages.append(web_stage({"mesh": "process:mesh", **{f"lod{n}": f"lods:lod{n}" for n in range(1, lods + 1)}}))
    stages += engines.engine_tail_stages(
        engine,
        p,
        "process:mesh",
        timeout_s=900 if engine.id in ("godot", "unreal", "unity") else None,
        engine_marks="engine-verified",
        approval_before_package=True,
        extras=packed,
    )
    return stages


def prop3d_stages(p: dict) -> list[Stage]:
    if p.get("fix_version"):
        return spot_fix_stages(
            p, prop3d_stages({**p, "fix_version": None, "skin_version": None, "source": "import", "path": "-"})
        )
    if p.get("skin_version"):
        return skin_stages(p, prop3d_stages({**p, "skin_version": None, "source": "import", "path": "-"}), False)
    source = p.get("source") or "procedural"
    if source not in SOURCES:
        raise ValueError(f"source must be one of {', '.join(SOURCES)}")
    cap, provider = SOURCES[source]
    height = positive_number(p, "target_height_m", None)
    name = slug(p.get("name") or "prop").replace("-", "_")
    seed = p.get("seed")
    if seed is None:
        seed = random.randrange(2**31)
        p["seed"] = seed  # record so the run is reproducible via the manifest
    seed = int(seed)
    src_params: dict = {"seed": seed}
    src_inputs: dict = {}
    stages: list[Stage] = []
    if source == "procedural":
        src_params.update(recipe=p.get("recipe") or "crate", height_m=height or 1.0, name=name)
    elif source == "kiln":
        src_params.update(name=name, template=p.get("template") or "bean", style=p.get("style") or None)
        if p.get("kiln_source"):
            src_params["source"] = p["kiln_source"]
    elif source == "image":
        stages.append(
            Stage(
                "reference",
                capability="source.import",
                provider="file-import",
                title="Reference picture",
                params={
                    "path": required(p, "image", "a picture"),
                    "licence": p.get("image_licence") or "unknown",
                    "licence_note": picture_note(p),
                },
            )
        )
        brushed, front_picture = brush_stages(p, seed, "front", "reference:source")
        stages += brushed
        src_inputs = {"image": front_picture}
        # Cut the subject out here when BiRefNet is set up; otherwise the 3D provider does it.
        # Hunyuan3D and Stable Fast 3D cannot, so for them the stage is always planned and a missing
        # BiRefNet stops the plan. So does asking to see the cut-out, which needs the stage.
        look = is_yes(p, "approve_cutout", "no")
        if (
            look
            or BirefNet().detect().installed
            or p.get("provider.source") in ("hunyuan3d", "sf3d")
            or p.get("hero_face") == "yes"
        ):
            stages.append(
                Stage(
                    "cutout",
                    capability="image.remove-background",
                    provider="birefnet",
                    title="Remove the background",
                    inputs={"image": front_picture},
                    approval="after" if look else None,
                )
            )
            src_inputs = {"image": "cutout:image"}
    elif source == "addon":
        src_params.update(
            addon=required(p, "addon", "an installed add-on's id"),
            tool=required(p, "addon_tool", "one of its tools"),
            inputs=p.get("addon_inputs") or "",
        )
    elif source == "import":
        src_params = {
            "path": required(p, "path", "a model file"),
            "licence": p.get("licence") or "unknown",
            "licence_note": p.get("licence_note") or "",
        }
    mesh_name = "source" if source == "import" else "mesh"
    src_provider = p.get("provider.source") or provider
    back = source == "image" and wants_back(p)
    if source == "image" and not back and any(b["on"] == "back" for b in brush_strokes(p)):
        raise ValueError("there is no back picture to brush: set back_view=draw or give back_image")
    sides = source == "image" and wants_sides(p)
    if back:
        if src_provider != "pixal3d":
            raise ValueError("a back picture needs Pixal3D (provider.source=pixal3d)")
        cap = "mesh.generate.from-views"
        front = src_inputs["image"]
        stages += back_stages(p, seed, front)
        src_inputs = {**src_inputs, "back": "back-cutout:image"}
        if sides:
            more, wired = side_stages(p, seed, front)
            stages += more
            src_inputs.update(wired)
    stages += [
        Stage(
            "source",
            capability=cap,
            provider=src_provider,
            title="Make the mesh",
            params=src_params,
            inputs=src_inputs,
            marks="generated",
        ),
    ]
    start = "source"
    if source == "image":
        paint = pixel_match(p, src_provider, back)
        stages += paint
        start = "pixel-match" if paint else start
    stages += prop3d_tail_stages(p, mesh_name=mesh_name, start_from=start, generated=source == "image")
    return stages


PROP_3D = Pipeline(
    id="prop-3d",
    title="3D prop",
    category="prop",
    description="A static prop for a game engine: make or bring a mesh, clean it up in Blender, validate it, "
    "check it imports in Godot, and package it with its manifest and licences.",
    params=[
        ParamSpec(
            "source",
            "Where the mesh comes from",
            "choice",
            "procedural",
            list(SOURCES),
            "procedural: Blender recipe · kiln: KILN text-to-3D compiler · image: Pixal3D from a picture · import: a GLB you have · addon: an installed add-on makes it",
        ),
        ParamSpec("recipe", "Recipe", "choice", "crate", list(RECIPES), show_when={"source": ["procedural"]}),
        ParamSpec(
            "template",
            "KILN template",
            "text",
            "bean",
            help="a kiln-gen `new model --template` name",
            show_when={"source": ["kiln"]},
        ),
        ParamSpec("style", "KILN style", "text", None, show_when={"source": ["kiln"]}),
        ParamSpec(
            "kiln_source",
            "KILN source (.kiln.yaml)",
            "textarea",
            None,
            help="optional; its name: must match the asset name",
            show_when={"source": ["kiln"]},
        ),
        ParamSpec(
            "image",
            "Picture of the object",
            "file",
            None,
            help="PNG/JPEG, one object, plain background",
            show_when={"source": ["image"]},
        ),
        ParamSpec(
            "picture_model",
            "Picture model",
            "choice",
            "flux",
            ["flux", "qwen"],
            help="draws the pictures: FLUX.2 Klein, or Qwen-Image (approve its licence warning first)",
        ),
        ParamSpec(
            "back_view",
            "Back of the subject",
            "choice",
            "none",
            ["none", "draw"],
            help="draw: the back is drawn from the front picture and both shape the model",
            show_when={"source": ["image"]},
        ),
        ParamSpec(
            "back_image",
            "Picture from behind",
            "file",
            None,
            help="your own back view: same pose, size and framing; used instead of drawing one",
            show_when={"source": ["image"]},
        ),
        ParamSpec(
            "side_view",
            "Sides of the subject",
            "choice",
            "none",
            ["none", "draw"],
            help="draw: the right side is drawn and mirrored for the left; needs a back view",
            show_when={"source": ["image"]},
        ),
        ParamSpec(
            "right_image",
            "Picture of its right side",
            "file",
            None,
            help="seen from its right, its front pointing to the picture's right edge",
            show_when={"source": ["image"]},
        ),
        ParamSpec(
            "left_image",
            "Picture of its left side",
            "file",
            None,
            help="optional; without it the right side is mirrored",
            show_when={"source": ["image"]},
        ),
        ParamSpec(
            "approve_cutout",
            "Check the cut-out first",
            "choice",
            "no",
            ["no", "yes"],
            help="yes: wait for your approval of the background removal before the mesh is made (needs BiRefNet)",
            show_when={"source": ["image"]},
        ),
        ParamSpec(
            "pixel_match",
            "Paint from the picture",
            "choice",
            "yes",
            ["yes", "no"],
            help="copy the picture's own pixels onto the parts it can see",
            show_when={"source": ["image"]},
        ),
        ParamSpec(
            "image_licence",
            "Picture's licence",
            "choice",
            "unknown",
            ["unknown", "not-applicable", "commercial-clear", "conditional", "non-commercial"],
            show_when={"source": ["image"]},
        ),
        ParamSpec(
            "provider.source",
            "Image-to-3D provider",
            "choice",
            "pixal3d",
            ["pixal3d", "trellis-cpp", "hunyuan3d", "sf3d", "meshy", "hf-trellis"],
            help="Pixal3D and trellis-cpp (TRELLIS.2) run on this machine; hunyuan3d (not for the EU, UK or South Korea) and sf3d (free under US$1M revenue) are off until you agree to their licences; Meshy (paid) and hf-trellis (TRELLIS on a public Hugging Face Space) are remote and upload your image",
            show_when={"source": ["image"]},
        ),
        ParamSpec(
            "addon",
            "Add-on",
            "text",
            None,
            help="the id of an installed add-on (Models & tools)",
            show_when={"source": ["addon"]},
        ),
        ParamSpec("addon_tool", "Its tool", "text", None, show_when={"source": ["addon"]}),
        ParamSpec(
            "addon_inputs",
            "Tool inputs",
            "textarea",
            None,
            help="one name=value per line",
            show_when={"source": ["addon"]},
        ),
        ParamSpec("path", "Model file", "file", None, show_when={"source": ["import"]}),
        ParamSpec(
            "licence",
            "File's licence",
            "choice",
            "unknown",
            ["unknown", "not-applicable", "commercial-clear", "conditional", "non-commercial"],
            help="what you know about the file's rights; recorded as your declaration, not as verified",
            show_when={"source": ["import"]},
        ),
        ParamSpec("licence_note", "Licence note", "text", None, show_when={"source": ["image", "import"]}),
        ParamSpec(
            "upright",
            "Stand it upright",
            "choice",
            "auto",
            ["auto", "yes", "no"],
            help="auto: models made from a picture are straightened, your own files are not",
            show_when={"source": ["image", "import"]},
        ),
        ParamSpec("seed", "Seed", "number", 1),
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
        ParamSpec(
            "skin_version",
            "New skin for version",
            "text",
            None,
            help="e.g. v0001: new paint on that version's shape, so its rig and motions still fit",
        ),
        ParamSpec("skin", "What to change", "text", None, help="e.g. make the skirt gold"),
        ParamSpec("skin_seed", "Skin seed", "number", None, help="another number draws the new picture again"),
        ParamSpec(
            "fix_version",
            "Fix spots on version",
            "text",
            None,
            help="e.g. v0001: reuse that version's mesh and repair the marked spots",
        ),
        ParamSpec("spots", "Spots", "textarea", None, help="mode,x,y,z,size; … with mode fill, smooth or repaint"),
        ParamSpec(
            "brushes",
            "Picture brush",
            "textarea",
            None,
            help='[{"on": "front" or "back", "mask": a PNG, white where painted, "text": what goes there}]',
            show_when={"source": ["image"]},
        ),
    ],
    build=prop3d_stages,
    main_artifact="process:mesh",
)
