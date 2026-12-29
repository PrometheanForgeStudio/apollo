"""The step that checks sprites."""

from __future__ import annotations

import json

from tools.core import validation
from tools.core.pipeline import RunState, StageFailed
from tools.core.providers import StageContext, StageOutput
from tools.core.storage import read_json


def validate_sprites(state: RunState, ctx: StageContext) -> StageOutput:
    r = validation.Report("sprite-2d", str(ctx.inputs["report"]))
    colours, clear = ctx.params["colours"], ctx.params["transparent"]
    for s in read_json(ctx.inputs["report"])["sprites"]:
        name = s["name"]
        r.add(
            f"{name}.drawn",
            f"{name}: has something in it",
            "error",
            "pass" if s["shown_share"] > 0 else "fail",
            s["shown_share"],
            "more than 0",
        )
        if clear:
            # A sprite that fills its box edge to edge (a tile, a card) is fine; say so, do not fail it.
            r.add(
                f"{name}.clear",
                f"{name}: has see-through pixels",
                "warning",
                "pass" if s["clear_share"] > 0 else "fail",
                s["clear_share"],
                "more than 0",
                "" if s["clear_share"] > 0 else "nothing was cut out around it",
            )
        if colours:
            r.add(
                f"{name}.colours",
                f"{name}: colour limit",
                "error",
                "pass" if s["colours"] <= colours else "fail",
                s["colours"],
                f"at most {colours}",
            )
        r.add(f"{name}.size", f"{name}: size", "info", "pass", f"{s['width']}x{s['height']}")
    for n, grid in enumerate(read_json(ctx.inputs["report"]).get("grids", []), 1):
        r.add(
            f"picture{n}.grid",
            f"Picture {n}: real pixels from its grid",
            "warning",
            "pass" if grid else "fail",
            f"blocks of {grid['pitch_x']:.1f} px" + (", grid lines follow the edges" if grid["drifting"] else "")
            if grid
            else "no grid found",
            "a pixel grid",
            "" if grid else "shrunk to the size asked for instead: these are not the painted pixels",
        )
    out = ctx.work_dir / "validation.json"
    out.write_text(json.dumps(r.to_dict(), indent=2), encoding="utf-8")
    state.record["validation"] = {
        "profile": "sprite-2d",
        "passed": r.passed,
        "counts": r.counts(),
        "report": out.relative_to(state.version_dir).as_posix(),
    }
    if not r.passed:
        raise StageFailed("validation failed: see the report")
    return StageOutput({"report": out}, kinds={"report": "report.json"}, metadata=r.counts())
