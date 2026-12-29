"""Resolving a pipeline into the stages of one run and the providers that will do them."""

from __future__ import annotations

from typing import Any

from tools.core.approvals import approval_state
from tools.core.hardware import probe
from tools.core.pipeline.model import Pipeline, PlanError, RunState, Stage, validate_dag
from tools.core.providers import (EXTERNAL, NOT_INSTALLED, OTHER_MACHINE, REDUCED, SUITABLE, Registry, StageContext,
                                  StageOutput, assess)
from tools.core.storage import write_json


def plan(pipeline: Pipeline, params: dict, registry: Registry, allow_remote: bool = False,
         approvals: list[dict] | None = None) -> tuple[list[Stage], list[dict]]:
    """Resolve stages and providers. Raises PlanError with every problem found.

    `approvals` are the version's recorded gate decisions, so the plan can report
    each gate's current state (pending / approved / rejected) to the caller.
    """
    try:
        stages = pipeline.build(params)
    except (ValueError, TypeError, KeyError) as e:
        # A bad parameter value is the user's to fix: say which, not where in the code.
        raise PlanError(str(e.args[0]) if e.args else str(e)) from None
    validate_dag(stages)
    hw = probe()
    problems, rows = [], []
    by_stage = {a.get("stage_id"): a for a in (approvals or [])}
    for s in stages:
        row: dict[str, Any] = {"id": s.id, "title": s.title or s.id, "capability": s.capability,
                               "params": s.params, "inputs": s.inputs, "optional": s.optional, "marks": s.marks,
                               "approval": s.approval}
        if s.approval:
            row["approval_state"] = by_stage.get(s.id, {}).get("state", "pending")
        else:
            row["approval_state"] = None
        if s.capability:
            pid = params.get(f"provider.{s.id}") or s.provider
            candidates = registry.for_capability(s.capability)
            if not pid and candidates:
                pid = candidates[0].id
            try:
                prov = registry.get(pid) if pid else None
            except KeyError as e:
                prov = None
                problems.append(f"{s.id}: {e}")
            if prov and not prov.capability(s.capability):
                problems.append(f"{s.id}: provider {pid} cannot do {s.capability}")
                prov = None
            if prov:
                status = prov.detect()
                a = assess(prov, hw, status)
                row.update(provider=prov.id, provider_name=prov.name, provider_version=status.version,
                           assessment={"level": a.level, "reasons": a.reasons},
                           licences=[lic.to_dict() for lic in prov.licences], remote=prov.remote)
                usable = a.level in (SUITABLE, REDUCED) or (a.level == EXTERNAL and allow_remote)
                if not usable:
                    msg = f"{s.id}: {prov.name} is {a.level}" + (f" ({'; '.join(a.reasons)})" if a.reasons else "")
                    if a.level == EXTERNAL:
                        msg += "; remote providers need --allow-remote for this run"
                    if s.optional and a.level in (NOT_INSTALLED, OTHER_MACHINE):
                        row["skip_reason"] = msg
                    else:
                        problems.append(msg)
            elif s.capability and not candidates:
                problems.append(f"{s.id}: no provider offers {s.capability}")
        else:
            row["provider"] = "apollo"
        rows.append(row)
    if problems:
        raise PlanError("; ".join(problems))
    return stages, rows


REQUEST_GATE = "request"


def with_request_gate(stages: list[Stage], rows: list[dict], pipeline: Pipeline, record: dict) -> tuple[list[Stage], list[dict]]:
    """A gate in front of a run somebody else asked for: a person reads what would run, with which
    parameters, and nothing happens until they approve."""
    def write(state: RunState, ctx: StageContext) -> StageOutput:
        out = ctx.work_dir / "request.json"
        write_json(out, {"asked_by": record["requested_by"], "pipeline": pipeline.id, "params": record["params"]})
        return StageOutput({"request": out}, kinds={"request": "report.json"})

    title = f"Run {pipeline.title}, asked for by {record['requested_by']}"
    gate = Stage(REQUEST_GATE, builtin=write, title=title, approval="before")
    row = {"id": gate.id, "title": title, "capability": None, "params": {}, "inputs": {}, "optional": False,
           "marks": None, "approval": "before", "provider": "apollo",
           "approval_state": approval_state(record, gate.id) or "pending"}
    return [gate, *stages], [row, *rows]
