"""Sprites drawn part by part, and their preview."""

from __future__ import annotations

import json
import shutil

from tools.core.pipeline import RunState, StageFailed
from tools.core.pipelines.steps.versions import take
from tools.core.providers import StageContext, StageOutput
from tools.core.storage import slug


def sprite_preview(state: RunState, ctx: StageContext) -> StageOutput:
    """The library's thumbnail: the atlas itself."""
    out = ctx.work_dir / "preview.png"
    shutil.copy2(ctx.inputs["image"], out)
    return StageOutput({"png": out}, kinds={"png": "image.png"})


def _shares(value, count: int, what: str) -> list[float]:
    numbers = [float(v) for v in value]
    if len(numbers) != count or not all(0 <= v <= 1 for v in numbers):
        raise ValueError(f"{what} must be {count} numbers from 0 to 1")
    return numbers


def animation_parts(p: dict) -> list[dict] | None:
    """The parts to draw on their own: [{"name", "box": [x0, y0, x1, y1]}] with the box as shares of
    the whole picture. Optional: "describe" (what to draw), "seed", "pivot" [x, y], "from" (a version
    to reuse the drawing of) and "place" {"cx", "cy", "size", "angle"}."""
    given = p.get("parts")  # a version keeps a list; one typed into the form is still text
    if not given or (isinstance(given, str) and not given.strip()):
        return None
    shape = 'parts must be a list like [{"name": "arm", "box": [0.1, 0.2, 0.4, 0.6]}]'
    try:
        given = json.loads(given) if isinstance(given, str) else given
        parts = []
        for m in given:
            name = slug(str(m["name"]))
            part = {"name": name, "box": _shares(m["box"], 4, f"{name}: box")}
            if part["box"][0] >= part["box"][2] or part["box"][1] >= part["box"][3]:
                raise ValueError(f"{name}: a box needs x0 < x1 and y0 < y1")
            if m.get("describe"):
                part["describe"] = str(m["describe"])[:300]
            if m.get("seed") not in (None, ""):
                part["seed"] = int(m["seed"])
            if m.get("pivot"):
                part["pivot"] = _shares(m["pivot"], 2, f"{name}: pivot")
            if m.get("from"):
                part["from"] = str(m["from"])
            if m.get("place"):
                place = {k: float(m["place"][k]) for k in ("cx", "cy", "size", "angle")}
                if not (
                    -0.5 <= place["cx"] <= 1.5
                    and -0.5 <= place["cy"] <= 1.5
                    and 0.01 <= place["size"] <= 2
                    and -360 <= place["angle"] <= 360
                ):
                    raise ValueError(f"{name}: its place is out of range")
                part["place"] = place
            parts.append(part)
    except json.JSONDecodeError:
        raise ValueError(shape) from None
    except (KeyError, TypeError):
        raise ValueError(shape) from None
    names = [m["name"] for m in parts]
    if (
        not parts
        or len(parts) > 24
        or len(set(names)) != len(names)
        or {"atlas", "report", "assembled", "placement"} & set(names)
    ):
        raise ValueError("give 1 to 24 parts, each with its own name (not atlas, report, assembled or placement)")
    return parts


def part_drawing(name: str):
    """Reuse a part an earlier version drew, so moving one does not draw it again."""

    def run(state: RunState, ctx: StageContext) -> StageOutput:
        version = ctx.params["version"]
        _, files, kinds, licences = take(state, ctx, version, {"image": f"part-cut-{name}:image"}, ("image",))
        return StageOutput(files, kinds=kinds, licences=licences, metadata={"from_version": version})

    run.part = name
    return run


def parts_base(state: RunState, ctx: StageContext) -> StageOutput:
    """The whole picture of an earlier 2D version, to make its parts from."""
    version = ctx.params["version"]
    old = state.library.get_version(state.record["asset_id"], version)
    ref = next((r for r in ("base:picture", "cutout-1:image") if r in old["artifacts"]), None)
    if ref is None or "cutout-2:image" in old["artifacts"]:
        raise StageFailed(f"parts are made from a version with one picture and a removed background, not {version}")
    _, files, kinds, licences = take(state, ctx, version, {"picture": ref}, ("picture",))
    return StageOutput(files, kinds=kinds, licences=licences, metadata={"from_version": version})
