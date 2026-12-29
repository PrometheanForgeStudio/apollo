"""The steps that read what an engine said of a model."""

from __future__ import annotations

from pathlib import Path

from tools.core import glb, validation
from tools.core.pipeline import RunState, StageFailed
from tools.core.providers import StageContext, StageOutput
from tools.core.storage import read_json


def _engine_report_path(ctx: StageContext) -> Path:
    """The engine importer's report, whatever input key the stage wired it under.

    The engine tail stages wire it under ``"engine"``; hand-built stages in
    tests may use ``"godot"`` or ``"unreal"``. Accept all of them.
    """
    return ctx.inputs.get("engine") or ctx.inputs.get("godot") or ctx.inputs.get("unreal") or ctx.inputs.get("unity")


def godot_verdict(state: RunState, ctx: StageContext) -> StageOutput:
    raw = read_json(_engine_report_path(ctx))
    height = (glb.read(ctx.inputs["mesh"]).size or [0, 0, 0])[1]
    report = validation.validate_godot_import(raw, height)
    out = ctx.work_dir / "engine-validation.json"
    data = validation.write(report, out)
    state.record["engine_validation"] = {
        "engine": "godot",
        "passed": data["passed"],
        "counts": data["counts"],
        "report": out.relative_to(state.version_dir).as_posix(),
    }
    if not report.passed:
        raise StageFailed(
            "Godot check failed: "
            + "; ".join(c.label for c in report.checks if c.severity == "error" and c.status == "fail")
        )
    return StageOutput({"report": out}, kinds={"report": "report.json"}, metadata=data["counts"])


def unreal_verdict(state: RunState, ctx: StageContext) -> StageOutput:
    raw = read_json(_engine_report_path(ctx))
    report = validation.validate_unreal_import(raw)
    out = ctx.work_dir / "engine-validation.json"
    data = validation.write(report, out)
    state.record["engine_validation"] = {
        "engine": "unreal",
        "passed": data["passed"],
        "counts": data["counts"],
        "report": out.relative_to(state.version_dir).as_posix(),
    }
    if not report.passed:
        raise StageFailed(
            "Unreal check failed: "
            + "; ".join(c.label for c in report.checks if c.severity == "error" and c.status == "fail")
        )
    return StageOutput({"report": out}, kinds={"report": "report.json"}, metadata=data["counts"])


def unity_verdict(state: RunState, ctx: StageContext) -> StageOutput:
    raw = read_json(_engine_report_path(ctx))
    report = validation.validate_unity_import(raw)
    out = ctx.work_dir / "engine-validation.json"
    data = validation.write(report, out)
    state.record["engine_validation"] = {
        "engine": "unity",
        "passed": data["passed"],
        "counts": data["counts"],
        "report": out.relative_to(state.version_dir).as_posix(),
    }
    if not report.passed:
        raise StageFailed(
            "Unity check failed: "
            + "; ".join(c.label for c in report.checks if c.severity == "error" and c.status == "fail")
        )
    return StageOutput({"report": out}, kinds={"report": "report.json"}, metadata=data["counts"])
