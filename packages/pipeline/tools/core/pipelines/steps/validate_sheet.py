"""The step that validates each prop of a sheet."""

from __future__ import annotations

import json

from tools.core import validation
from tools.core.pipeline import RunState, StageFailed
from tools.core.pipelines.steps.package_sheet import sheet_props
from tools.core.pipelines.steps.versions import stage_of
from tools.core.providers import StageContext, StageOutput
from tools.core.storage import read_json


def validate_sheet(state: RunState, ctx: StageContext) -> StageOutput:
    details = {p["name"]: p for p in read_json(ctx.inputs["report"])["props"]}
    results = {}
    made = stage_of(state, ctx.inputs["report"])
    for name in sheet_props(state, made):
        mesh = state.artifact_path(f"{made}:{name}")
        params = {**ctx.params, "target_height_m": details[name]["height_m"]}
        results[name] = validation.validate_prop_3d(mesh, params, details[name]["processing"]).to_dict()
    out = ctx.work_dir / "validation.json"
    out.write_text(json.dumps({"profile": "prop-3d", "props": results}, indent=2))
    passed = all(r["passed"] for r in results.values())
    counts = {k: sum(r["counts"][k] for r in results.values()) for k in next(iter(results.values()))["counts"]}
    state.record["validation"] = {
        "profile": "prop-3d",
        "passed": passed,
        "counts": counts,
        "report": out.relative_to(state.version_dir).as_posix(),
        "stage": made,
    }
    if not passed:
        failed = [n for n, r in results.items() if not r["passed"]]
        raise StageFailed(f"validation failed for {', '.join(failed)}; see the report")
    return StageOutput({"report": out}, kinds={"report": "report.json"}, metadata=counts)
