"""The step that validates a prop."""

from __future__ import annotations

from tools.core import glb, quality, validation
from tools.core.pipeline import RunState, StageFailed
from tools.core.providers import StageContext, StageOutput
from tools.core.storage import read_json


def validate_prop(state: RunState, ctx: StageContext) -> StageOutput:
    processing = None
    rep = ctx.inputs.get("processing")
    if rep and rep.exists():
        processing = read_json(rep)
    report = validation.validate_prop_3d(ctx.inputs["mesh"], ctx.params, processing)
    meant = state.library.defaults() | {k: v for k, v in state.library.get(state.record["asset_id"]).items() if v}
    if report.checks[0].status == "pass":
        quality.advise(report, glb.read(ctx.inputs["mesh"]), meant)
    out = ctx.work_dir / "validation.json"
    data = validation.write(report, out)
    state.record["validation"] = {
        "profile": data["profile"],
        "passed": data["passed"],
        "counts": data["counts"],
        "report": out.relative_to(state.version_dir).as_posix(),
    }
    if not report.passed and not ctx.params.get("report_only"):
        failed = [
            f"{c.label} ({c.measured} vs {c.expected})"
            for c in report.checks
            if c.severity == "error" and c.status == "fail"
        ]
        raise StageFailed("validation failed: " + "; ".join(failed))
    return StageOutput({"report": out}, kinds={"report": "report.json"}, metadata=data["counts"])
