"""The stages that draw and use the views of a picture."""

from __future__ import annotations

import json

from hephaestus.pipeline import Stage
from muse.models.pixel_match.provider import PixelMatch


def brush_strokes(p: dict) -> list[dict]:
    """The picture brush's work, in order: [{"on": "front"|"back", "mask": path, "text": what goes there}]."""
    items = p.get("brushes") or []
    try:
        if isinstance(items, str):  # the command line hands over a list already, a form hands over text
            items = json.loads(items.strip() or "[]")
        brushes = [{k: str(item[k]).strip() for k in ("on", "mask", "text")} for item in items]
    except (ValueError, TypeError, KeyError):
        raise ValueError('brushes must be a list of {"on", "mask", "text"}') from None
    if not all(b["on"] in ("front", "back") and b["mask"] and b["text"] for b in brushes):
        raise ValueError("each brush needs on (front or back), a mask and the text for what goes there")
    return brushes


def brush_stages(p: dict, seed: int, on: str, picture: str) -> tuple[list[Stage], str]:
    """The brush strokes on one picture, and the artifact that is now that picture. The last one
    waits for approval, so the picture is looked at before a model is made from it."""
    stages: list[Stage] = []
    mine = [b for b in brush_strokes(p) if b["on"] == on]
    for n, brush in enumerate(mine, 1):
        stages.append(
            Stage(
                f"mask-{on}-{n}",
                capability="source.import",
                provider="file-import",
                title=f"Brush stroke {n} ({on})",
                params={
                    "path": brush["mask"],
                    "licence": "not-applicable",
                    "licence_note": "brush mask",
                    "made_in_apollo": True,
                },
            )
        )
        stages.append(
            Stage(
                f"brush-{on}-{n}",
                capability="image.brush",
                provider=picture_provider(p),
                title=f"Brush the {on} picture",
                params={"seed": seed, "instruction": brush["text"]},
                inputs={"image": picture, "mask": f"mask-{on}-{n}:source"},
                marks="generated",
                timeout_s=1800,
                approval="after" if n == len(mine) else None,
            )
        )
        picture = f"brush-{on}-{n}:image"
    return stages, picture


def picture_provider(p: dict, edit: bool = True) -> str:
    """The provider of the chosen picture model."""
    model = p.get("picture_model") or "flux"
    if model == "hf" and not edit:
        return "hf-flux"  # remote; redrawing views of it stays on this machine
    if model not in ("flux", "qwen", "hf"):
        raise ValueError(f"picture_model must be flux, qwen or hf, not {model!r}")
    if model == "qwen":
        return "qwen-views" if edit else "qwen-image"
    return "flux2-back-view" if edit else "mflux-flux2"


def picture_note(p: dict) -> str:
    """The note on a given picture: the form's one note, or `image_licence_note` from the command line."""
    return p.get("image_licence_note") or p.get("licence_note") or ""


def wants_back(p: dict) -> bool:
    """A back picture was given, or asked to be drawn."""
    choice = p.get("back_view") or "none"
    if choice not in ("none", "draw"):
        raise ValueError(f"back_view must be none or draw, not {choice!r}")
    return choice == "draw" or bool(str(p.get("back_image") or "").strip())


def back_stages(p: dict, seed: int, front: str) -> list[Stage]:
    """The back picture, cut out: the user's own, or one drawn from the front (`front` artifact)."""
    given = str(p.get("back_image") or "").strip()
    if given:
        first = Stage(
            "back",
            capability="source.import",
            provider="file-import",
            title="Back picture",
            params={"path": given, "licence": p.get("image_licence") or "unknown", "licence_note": picture_note(p)},
        )
        picture = "back:source"
    else:
        first = Stage(
            "back",
            capability="image.draw-back",
            provider=picture_provider(p),
            title="Draw the back",
            params={"seed": seed},
            inputs={"image": front},
            marks="generated",
            timeout_s=1800,
        )
        picture = "back:image"
    brushed, picture = brush_stages(p, seed, "back", picture)
    return [
        first,
        *brushed,
        Stage(
            "back-cutout",
            capability="image.remove-background",
            provider="birefnet",
            title="Cut out the back",
            inputs={"image": picture},
        ),
    ]


def wants_sides(p: dict) -> bool:
    """A side picture was given, or asked to be drawn."""
    choice = p.get("side_view") or "none"
    if choice not in ("none", "draw"):
        raise ValueError(f"side_view must be none or draw, not {choice!r}")
    right, left = (str(p.get(n) or "").strip() for n in ("right_image", "left_image"))
    if left and not right:
        raise ValueError("a left side picture goes with a right one (right_image)")
    wanted = choice == "draw" or bool(right)
    if wanted and not wants_back(p):
        raise ValueError("side views go with a back view: set back_view=draw or give back_image")
    return wanted


def side_stages(p: dict, seed: int, front: str) -> tuple[list[Stage], dict]:
    """The side pictures, cut out, and how they are wired into the source stage. Without a left
    picture the engine's left view is the right one mirrored."""
    licence = {"licence": p.get("image_licence") or "unknown", "licence_note": picture_note(p)}
    stages: list[Stage] = []
    inputs: dict = {}
    for side, name in (("right", "right_image"), ("left", "left_image")):
        given = str(p.get(name) or "").strip()
        if given:
            stages.append(
                Stage(
                    side,
                    capability="source.import",
                    provider="file-import",
                    title=f"{side.title()} side picture",
                    params={"path": given, **licence},
                )
            )
            picture = f"{side}:source"
        elif side == "right":
            stages.append(
                Stage(
                    side,
                    capability="image.draw-side",
                    provider=picture_provider(p),
                    title="Draw the side",
                    params={"seed": seed},
                    inputs={"image": front},
                    marks="generated",
                    timeout_s=1800,
                )
            )
            picture = f"{side}:image"
        else:
            continue
        stages.append(
            Stage(
                f"{side}-cutout",
                capability="image.remove-background",
                provider="birefnet",
                title=f"Cut out the {side} side",
                inputs={"image": picture},
            )
        )
        inputs[side] = f"{side}-cutout:image"
    return stages, inputs


def pixel_match(p: dict, provider: str, back: bool = False) -> list[Stage]:
    """The picture's own pixels on the model, when it was made here and the venv can paint."""
    choice = p.get("pixel_match") or "yes"
    if choice not in ("yes", "no"):
        raise ValueError(f"pixel_match must be yes or no, not {choice!r}")
    if choice == "no" or provider != "pixal3d" or not PixelMatch().detect().installed:
        return []
    return [
        Stage(
            "pixel-match",
            capability="mesh.paint-from-photo",
            provider="pixel-match",
            title="Paint from the picture",
            timeout_s=1800,
            marks="generated",
            inputs={
                "mesh": "source:raw",
                "cameras": "source:cameras",
                "picture": "source:picture",
                **({"picture_back": "source:picture_back"} if back else {}),
            },
        )
    ]
