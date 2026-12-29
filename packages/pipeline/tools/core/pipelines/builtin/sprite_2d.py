"""The `sprite-2d` pipeline."""

from __future__ import annotations

import random

from tools.core.pipeline import ParamSpec, Pipeline, Stage
from tools.core.pipelines.builtin.views import picture_provider
from tools.core.pipelines.params import positive_number, ranged, required
from tools.core.pipelines.steps.package_sprites import package_sprites
from tools.core.pipelines.steps.sprite_parts import animation_parts, part_drawing, parts_base, sprite_preview
from tools.core.pipelines.steps.validate_sprites import validate_sprites


def _sprite_stages(p: dict) -> list[Stage]:
    """A description or a picture -> cut out -> sprites and an atlas -> validated, packaged."""
    parts = animation_parts(p)
    again = str(p.get("parts_version") or "").strip()
    source = "again" if again else p.get("source") or "prompt"
    if source not in ("prompt", "import", "again"):
        raise ValueError(f"source must be prompt or import, not {source!r}")
    for name, choices, default in (
        ("background", ("transparent", "keep"), "transparent"),
        ("split", ("no", "yes"), "no"),
        ("style", ("smooth", "pixel"), "smooth"),
        ("shape", ("tight", "square"), "tight"),
        ("svg", ("no", "yes"), "no"),
    ):
        if (p.get(name) or default) not in choices:
            raise ValueError(f"{name} must be one of {', '.join(choices)}, not {p[name]!r}")
    clear = (p.get("background") or "transparent") == "transparent"
    split = (p.get("split") or "no") == "yes"
    if split and not clear:
        raise ValueError("splitting into separate sprites needs a transparent background")
    pixel = (p.get("style") or "smooth") == "pixel"
    size = ranged(p, "size", None, 8, 4096)
    if parts and not again:
        raise ValueError("make the whole picture first, then its parts: give parts_version")
    if parts and (split or not clear or pixel):
        raise ValueError("animation parts are for smooth art with a transparent background, without splitting")
    colours = ranged(p, "colours", None, 2, 256)
    redraw = (p.get("redraw") or "no") == "yes" and pixel
    canvas = str(p.get("pixel_canvas") or "64")
    if (p.get("redraw") or "no") not in ("no", "yes") or canvas not in ("32", "64", "96", "128"):
        raise ValueError("redraw must be no or yes, and pixel_canvas 32, 64, 96 or 128")
    block = positive_number(p, "block", None)
    if block is not None and not 2 <= block <= 128:
        raise ValueError(f"block must be between 2 and 128, not {block}")
    padding = ranged(p, "padding", 2, 0, 256)

    stages: list[Stage] = []
    pictures: list[str] = []
    if again:
        stages.append(
            Stage(
                "base",
                builtin=parts_base,
                title=f"Take the picture of {again}",
                params={"version": again},
                marks="generated",
            )
        )
        pictures.append("base:picture")
    elif source == "prompt":
        prompt = str(p.get("prompt") or p.get("brief") or "").strip()
        if not prompt:
            raise ValueError("say what to draw (prompt)")
        count = ranged(p, "variations", 1, 1, 8)
        seed = p.get("seed")
        if seed in (None, ""):
            seed = random.randrange(2**31)
        p["seed"] = seed
        shape = {k: ranged(p, f"image_{k}", 768, 256, 2048) for k in ("width", "height")}
        for n in range(1, count + 1):
            stages.append(
                Stage(
                    f"draw-{n}",
                    capability="image.generate",
                    provider=picture_provider(p, False),
                    title=f"Draw picture {n}",
                    marks="generated",
                    timeout_s=1800,
                    params={
                        "prompt": prompt,
                        "seed": int(seed) + n - 1,
                        **shape,
                        "steps": ranged(p, "image_steps", 8 if picture_provider(p, False) == "qwen-image" else 4, 1, 50),
                    },
                )
            )
            pictures.append(f"draw-{n}:image")
    else:
        stages.append(
            Stage(
                "reference",
                capability="source.import",
                provider="file-import",
                title="Import the picture",
                params={
                    "path": required(p, "image", "a picture"),
                    "licence": p.get("image_licence") or "unknown",
                    "licence_note": p.get("licence_note") or "",
                },
                marks="generated",
            )
        )
        pictures.append("reference:source")
    if redraw and not again:
        for n, ref in enumerate(pictures, 1):
            stages.append(
                Stage(
                    f"pixelize-{n}",
                    capability="image.pixelize",
                    provider="mflux-pixelize",
                    title=f"Redraw picture {n} as pixel art",
                    inputs={"image": ref},
                    marks="generated",
                    timeout_s=1800,
                    params={"canvas": int(canvas), "seed": int(p.get("seed") or 1)},
                )
            )
            pictures[n - 1] = f"pixelize-{n}:image"
    if clear and not again:
        for n, ref in enumerate(pictures, 1):
            stages.append(
                Stage(
                    f"cutout-{n}",
                    capability="image.remove-background",
                    provider="birefnet",
                    title=f"Remove the background of picture {n}",
                    inputs={"image": ref},
                    marks="generated",
                )
            )
            pictures[n - 1] = f"cutout-{n}:image"
    inputs: dict[str, str] = {f"image_{n}": ref for n, ref in enumerate(pictures, 1)}
    if parts:
        # Each part is drawn whole from the whole picture, then fitted back into its box.
        for n, part in enumerate(parts, 1):
            name = part["name"]
            if part.get("from"):
                stages.append(
                    Stage(
                        f"part-cut-{name}",
                        builtin=part_drawing(name),
                        marks="generated",
                        title=f"Take {name} of {part['from']}",
                        params={"version": part["from"], "part": name},
                    )
                )
                continue
            seed = part.get("seed", int(p.get("seed") or 1) + n)
            stages.append(
                Stage(
                    f"part-{name}",
                    capability="image.part",
                    provider="mflux-part",
                    title=f"Draw {name}",
                    inputs={"image": pictures[0]},
                    marks="generated",
                    timeout_s=1800,
                    params={"what": part.get("describe") or name.replace("-", " "), "seed": seed},
                )
            )
            stages.append(
                Stage(
                    f"part-cut-{name}",
                    capability="image.remove-background",
                    provider="birefnet",
                    title=f"Remove the background of {name}",
                    inputs={"image": f"part-{name}:image"},
                    marks="generated",
                )
            )
        stages.append(
            Stage(
                "place",
                capability="image.place-parts",
                provider="place-parts",
                title="Put the parts in place",
                marks="processed",
                timeout_s=1800,
                params={"parts": parts},
                inputs={
                    "reference": pictures[0],
                    **{f"part_{m['name']}": f"part-cut-{m['name']}:image" for m in parts},
                },
            )
        )
        inputs = {"placement": "place:placement"}
    stages += [
        Stage(
            "sprites",
            capability="image.sprites",
            provider="sprite-process",
            title="Make the sprites",
            inputs=inputs,
            marks="processed",
            timeout_s=900,
            params={
                "transparent": clear,
                "split": split,
                "size": size,
                "pixel": pixel,
                "colours": colours,
                "padding": padding,
                "square": (p.get("shape") or "tight") == "square",
                "svg": (p.get("svg") or "no") == "yes",
                "block": block if pixel and not redraw else None,
                "lattice": 8 if redraw else None,
            },
        ),
        Stage("preview", builtin=sprite_preview, title="Preview", inputs={"image": "sprites:atlas"}),
        Stage(
            "validate",
            builtin=validate_sprites,
            title="Check the sprites",
            marks="validated",
            inputs={"report": "sprites:report"},
            params={"colours": colours, "transparent": clear},
            approval="after",
        ),
        Stage(
            "package",
            builtin=package_sprites,
            title="Package the sprites",
            inputs={"report": "validate:report", "atlas": "sprites:atlas"},
            marks="exported",
            approval="before",
        ),
    ]
    return stages


PICTURE_LICENCES = ["unknown", "not-applicable", "commercial-clear", "conditional", "non-commercial"]

SPRITE_2D = Pipeline(
    id="sprite-2d",
    title="2D image or sprite",
    category="sprite",
    description="Sprites, icons and other 2D pictures: draw from a description or bring a picture, cut out the "
    "background, resize or make pixel art, split a sheet, and pack an atlas. No engine import check.",
    params=[
        ParamSpec(
            "source",
            "Where the picture comes from",
            "choice",
            "prompt",
            ["prompt", "import"],
            "prompt: drawn from your description · import: a picture you have",
        ),
        ParamSpec(
            "prompt",
            "What to draw",
            "textarea",
            None,
            show_when={"source": ["prompt"]},
            help="describe the subject and the style, e.g. a red potion bottle, flat cartoon icon",
        ),
        ParamSpec(
            "picture_model",
            "Picture model",
            "choice",
            "flux",
            ["flux", "qwen"],
            show_when={"source": ["prompt"]},
            help="FLUX.2 Klein, or Qwen-Image (approve its licence warning first)",
        ),
        ParamSpec(
            "variations",
            "Variations",
            "number",
            1,
            help="1 to 8 pictures of the same description",
            show_when={"source": ["prompt"]},
        ),
        ParamSpec("seed", "Seed", "number", 1, show_when={"source": ["prompt"]}),
        ParamSpec("image_width", "Drawing width (px)", "number", 768, show_when={"source": ["prompt"]}),
        ParamSpec("image_height", "Drawing height (px)", "number", 768, show_when={"source": ["prompt"]}),
        ParamSpec(
            "image_steps",
            "Drawing steps",
            "number",
            None,
            show_when={"source": ["prompt"]},
            help="empty: 4 for FLUX, 8 for Qwen-Image",
        ),
        ParamSpec("image", "Picture", "file", None, show_when={"source": ["import"]}),
        ParamSpec(
            "image_licence",
            "Picture's licence",
            "choice",
            "unknown",
            PICTURE_LICENCES,
            show_when={"source": ["import"]},
        ),
        ParamSpec("licence_note", "Licence note", "text", None, show_when={"source": ["import"]}),
        ParamSpec(
            "background",
            "Background",
            "choice",
            "transparent",
            ["transparent", "keep"],
            help="keep: for full pictures such as cards and backgrounds",
        ),
        ParamSpec(
            "split",
            "Split into separate sprites",
            "choice",
            "no",
            ["no", "yes"],
            help="for a sheet of items with space between them",
        ),
        ParamSpec(
            "style",
            "Art style",
            "choice",
            "smooth",
            ["smooth", "pixel"],
            help="pixel: finds the painted pixel grid and keeps one real pixel per block; "
            "ask for pixel art in your description",
        ),
        ParamSpec(
            "redraw",
            "Redraw as pixel art (model)",
            "choice",
            "no",
            ["no", "yes"],
            show_when={"style": ["pixel"]},
            help="a model repaints the picture, smooth or not, on an exact pixel grid; needs XPixel "
            "(Models & tools > Downloads) and Apple Silicon",
        ),
        ParamSpec(
            "pixel_canvas",
            "Pixel canvas",
            "choice",
            "64",
            ["32", "64", "96", "128"],
            show_when={"style": ["pixel"], "redraw": ["yes"]},
            help="real pixels along the picture's longest side; the subject fills part of it",
        ),
        ParamSpec(
            "block",
            "Block size (px)",
            "number",
            None,
            show_when={"style": ["pixel"]},
            help="empty finds it; if the result looks wrong, give how wide one painted block is",
        ),
        ParamSpec(
            "size",
            "Longest side (px)",
            "number",
            None,
            help="empty keeps the size; pixel art with a grid keeps its own pixels and ignores this",
        ),
        ParamSpec(
            "svg",
            "Also as SVG",
            "choice",
            "no",
            ["no", "yes"],
            help="flat colour shapes; with separate or marked parts, one file with a group per part",
        ),
        ParamSpec(
            "parts",
            "Animation parts (JSON)",
            "textarea",
            None,
            help="usually made with 'Animation parts' on a finished version: each is drawn whole on its own",
        ),
        ParamSpec(
            "parts_version",
            "Parts of version",
            "text",
            None,
            help="e.g. v0001: that version's whole picture, without drawing it again",
        ),
        ParamSpec("colours", "Colour limit", "number", None, help="2 to 256; one palette for the whole set"),
        ParamSpec("padding", "Margin (px)", "number", 2),
        ParamSpec("shape", "Canvas", "choice", "tight", ["tight", "square"]),
    ],
    build=_sprite_stages,
    main_artifact="sprites:atlas",
)
