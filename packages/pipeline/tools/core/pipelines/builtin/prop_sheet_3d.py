"""The `prop-sheet-3d` pipeline."""

from __future__ import annotations

import random

from tools.core.pipeline import ParamSpec, Pipeline, Stage
from tools.core.pipelines.builtin.from_picture import made_from_picture
from tools.core.pipelines.params import cleanup, lod_count, positive_number, required, texture_format, is_yes
from tools.core.pipelines.steps.package_sheet import package_sheet
from tools.core.pipelines.steps.validate_sheet import validate_sheet


def _prop_sheet_stages(p: dict) -> list[Stage]:
    """One picture (or GLB) holding several props -> each split out, cleaned, validated and packaged."""
    budget = positive_number(p, "max_triangles", 5000, whole=True)
    texture = positive_number(p, "max_texture_px", 2048, whole=True)
    seed = p.get("seed")
    if seed is None:
        seed = random.randrange(2**31)
        p["seed"] = seed
    stages: list[Stage] = []
    if (p.get("source") or "image") == "image":
        stages, mesh = made_from_picture(p)
    else:
        stages.append(
            Stage(
                "source",
                capability="source.import",
                provider="file-import",
                title="Import the sheet mesh",
                params={
                    "path": required(p, "path", "a model file"),
                    "licence": p.get("licence") or "unknown",
                    "licence_note": p.get("licence_note") or "",
                },
                marks="generated",
            )
        )
        mesh = "source:source"
    stages += [
        Stage(
            "props",
            capability="mesh.split-props",
            provider="blender-props",
            title="Split into props",
            inputs={"mesh": mesh},
            marks="processed",
            timeout_s=3600,
            params={
                "max_triangles": budget,
                "target_height_m": positive_number(p, "target_height_m", None),
                "lods": lod_count({"lods": p.get("lods", "2")}),
                "max_texture_px": texture,
                "upright": True,
                "texture_format": texture_format(p),
                "cleanup": cleanup(p),
                "lod_bake": is_yes(p, "lod_bake", "yes"),
                "web_copy": is_yes(p, "web_copy", "no"),
            },
        ),
        Stage(
            "validate",
            builtin=validate_sheet,
            title="Validate each prop",
            marks="validated",
            inputs={"report": "props:report"},
            params={"max_triangles": budget, "max_texture_px": texture},
            approval="after",
        ),
        Stage(
            "package",
            builtin=package_sheet,
            title="Package the props",
            inputs={"report": "validate:report"},
            marks="exported",
            approval="before",
        ),
    ]
    return stages


PROP_SHEET_3D = Pipeline(
    id="prop-sheet-3d",
    title="Prop sheet",
    category="prop",
    description="Several props from one picture: make one mesh of the whole sheet, split it, clean and validate "
    "each prop, and package them together. No engine import check yet.",
    params=[
        ParamSpec(
            "source",
            "Where the sheet comes from",
            "choice",
            "image",
            ["image", "import"],
            "image: a picture of separate props with space between them · import: a GLB holding them",
        ),
        ParamSpec("image", "Picture of the props", "file", None, show_when={"source": ["image"]}),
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
        ParamSpec("path", "Model file", "file", None, show_when={"source": ["import"]}),
        ParamSpec(
            "licence",
            "File's licence",
            "choice",
            "unknown",
            ["unknown", "not-applicable", "commercial-clear", "conditional", "non-commercial"],
            show_when={"source": ["import"]},
        ),
        ParamSpec("licence_note", "Licence note", "text", None),
        ParamSpec("seed", "Seed", "number", 1),
        ParamSpec(
            "target_height_m", "Height of the tallest (m)", "number", 1.0, help="the others keep their relative size"
        ),
        ParamSpec(
            "max_triangles",
            "Triangles per prop",
            "number",
            None,
            help="empty: the most for the asset's detail tier, else 5,000",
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
        ParamSpec("lods", "Levels of detail", "choice", "2", ["0", "1", "2", "3"]),
    ],
    build=_prop_sheet_stages,
    main_artifact="props:prop_01",
)
