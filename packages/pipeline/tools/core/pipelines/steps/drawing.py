"""The steps of a drawing: render it, then check it."""

from __future__ import annotations

import json

from tools.core import drawing, validation
from tools.core.licensing import LicenceRecord
from tools.core.pipeline import RunState, StageFailed
from tools.core.providers import StageContext, StageOutput
from tools.core.providers.godot import GODOT_LICENCE, godot_exe
from tools.core.storage import read_json

LICENCES = ("unknown", "not-applicable", "conditional", "non-commercial")


def draw_svg(state: RunState, ctx: StageContext) -> StageOutput:
    text, scale = ctx.params["svg"], ctx.params["scale"]
    try:
        width, height = drawing.parse(text)
    except ValueError as e:
        raise StageFailed(str(e)) from e
    if not 0 < scale or max(width, height) * scale > drawing.SIDE_LIMIT:
        raise StageFailed(f"scale must give a picture of at most {drawing.SIDE_LIMIT} pixels a side")
    godot = godot_exe()
    if not godot:
        raise StageFailed("drawing an SVG needs Godot: install it from Models & tools > Downloads")
    svg = ctx.work_dir / "drawing.svg"
    svg.write_text(text, encoding="utf-8")
    png, measured = drawing.render(godot, svg, scale, ctx.work_dir, ctx.log, ctx.timeout_s, ctx.cancelled)
    report = ctx.work_dir / "report.json"
    report.write_text(json.dumps({**measured, "view": [width, height], "scale": scale}, indent=2), encoding="utf-8")
    licence = LicenceRecord("Drawing", ctx.params["licence"], notes=ctx.params["licence_note"] or None)
    return StageOutput(
        {"drawing": png, "vector": svg, "report": report},
        kinds={"drawing": "image.png", "vector": "image.svg", "report": "report.json"},
        licences=[licence, GODOT_LICENCE],
    )


def check_drawing(state: RunState, ctx: StageContext) -> StageOutput:
    measured = read_json(ctx.inputs["report"])
    r = validation.Report("drawing", str(ctx.inputs["report"]))
    used, view = measured["used"], measured["view"]
    r.add("drawn", "has something in it", "error", "pass" if used[2] and used[3] else "fail",
          f"{used[2]}x{used[3]} pixels", "more than nothing")
    for name, got in (("width", view[0]), ("height", view[1])):
        wanted = ctx.params.get(name)
        if wanted:
            r.add(name, f"drawn in a frame of the {name} asked for", "error",
                  "pass" if got == wanted else "fail", got, wanted)
    r.add("size", "picture size", "info", "pass", f"{measured['width']}x{measured['height']}")
    out = ctx.work_dir / "validation.json"
    out.write_text(json.dumps(r.to_dict(), indent=2), encoding="utf-8")
    state.record["validation"] = {"profile": "drawing", "passed": r.passed, "counts": r.counts(),
                                  "report": out.relative_to(state.version_dir).as_posix()}
    if not r.passed:
        raise StageFailed("validation failed: see the report")
    return StageOutput({"report": out}, kinds={"report": "report.json"}, metadata=r.counts())
