"""The pipeline engine: an explicit stage DAG, run with persistent state. See docs/PIPELINES.md.

A run belongs to one asset version. The resolved plan is written before anything runs; every
stage transition is saved atomically; a cancelled or failed version can be resumed, and stages
whose recorded outputs still match their checksums are not run again.
"""

from __future__ import annotations

import shutil
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from tools.core import procs, stage_cache
from tools.core.assets import LEVELS, Library
from tools.core.approvals import PENDING, REJECTED, approval_state, pending_approvals, set_approval
from tools.core.hardware import probe
from tools.core.licensing import LicenceRecord, combine
from tools.core.progress import Reporter
from tools.core.providers import (EXTERNAL, NOT_INSTALLED, OTHER_MACHINE, REDUCED, SUITABLE, UNSUPPORTED, Registry,
                                  StageContext, StageOutput, assess)
from tools.core.storage import FileLock, now, sha256, write_json

Builtin = Callable[["RunState", StageContext], StageOutput]

# Statuses a stage (and a version waiting on it) can be in while waiting on a
# human approval gate. They are *not* failures: the run pauses with exit 0 and
# `asset resume` continues once the gate is decided.
AWAITING_APPROVAL = "awaiting-approval"
REMOTE_ALLOWED = "remote providers allowed for this run"


@dataclass
class Stage:
    id: str
    capability: str | None = None          # provider stage: the capability it needs
    provider: str | None = None            # default provider id (overridable: params["provider.<id>"])
    builtin: Builtin | None = None         # engine-internal stage (validate, package)
    inputs: dict[str, str] = field(default_factory=dict)   # name -> "<stage>:<artifact>"
    params: dict[str, Any] = field(default_factory=dict)   # resolved params for this stage
    marks: str | None = None               # completion level reached when this stage passes
    idempotent: bool = True
    retries: int = 0
    timeout_s: float | None = None
    optional: bool = False                 # failure / unavailability recorded, run continues
    approval: str | None = None            # None | "before" | "after": human approval gate
    title: str = ""


@dataclass
class ParamSpec:
    name: str
    label: str
    kind: str = "text"            # text | number | choice | file | bool | textarea
    default: Any = None
    choices: list[str] | None = None
    help: str = ""
    required: bool = False
    show_when: dict[str, list[str]] | None = None   # {"source": ["image"]}


@dataclass
class Pipeline:
    id: str
    title: str
    category: str
    description: str
    params: list[ParamSpec]
    build: Callable[[dict], list[Stage]]
    main_artifact: str                     # "<stage>:<artifact>"
    follow_validate: bool = False          # the main model is whatever `validate` checked
    cached: bool = False                   # reuse a stage an earlier version made the same way

    def describe(self) -> dict:
        from dataclasses import asdict
        return {"id": self.id, "title": self.title, "category": self.category, "description": self.description,
                "params": [asdict(p) for p in self.params], "main_artifact": self.main_artifact}


class PlanError(ValueError):
    pass


class StageFailed(RuntimeError):
    pass


@dataclass
class RunState:
    library: Library
    record: dict
    version_dir: Path

    def artifact_path(self, ref: str) -> Path:
        art = self.record["artifacts"].get(ref)
        if not art:
            raise StageFailed(f"input {ref} was not produced")
        return self.version_dir / art["path"]

    def save(self) -> None:
        self.library.save_version(self.record)


def validate_dag(stages: list[Stage]) -> None:
    seen: set[str] = set()
    for s in stages:
        if s.id in seen:
            raise PlanError(f"stage id {s.id!r} used twice")
        if (s.capability is None) == (s.builtin is None):
            raise PlanError(f"stage {s.id}: needs exactly one of capability or builtin")
        for ref in s.inputs.values():
            src = ref.split(":", 1)[0]
            if src not in seen:
                raise PlanError(f"stage {s.id}: input {ref} does not come from an earlier stage")
        seen.add(s.id)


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


def _record_outputs(state: RunState, stage: Stage, prov_id: str, prov_version: str | None,
                    prov_licences: list[LicenceRecord], out: StageOutput) -> None:
    parents = list(stage.inputs.values())
    parent_components: list[LicenceRecord] = []
    for ref in parents:
        art = state.record["artifacts"].get(ref)
        if art and art.get("licence"):
            parent_components += [LicenceRecord.from_dict(c) for c in art["licence"]["components"]]
    own = list(prov_licences) + list(out.licences)
    seen, components = set(), []
    for lic in own + parent_components:
        key = (lic.component, lic.classification)
        if key not in seen:
            seen.add(key)
            components.append(lic)
    lic_summary = combine(components)
    for name, path in out.artifacts.items():
        path = Path(path)
        if not path.exists():
            raise StageFailed(f"{stage.id}: provider said it made {name} but {path} does not exist")
        if state.version_dir.resolve() not in path.resolve().parents:
            raise StageFailed(f"{stage.id}: {name} was written outside the stage folder")
        state.record["artifacts"][f"{stage.id}:{name}"] = {
            "name": name, "kind": out.kinds.get(name, "file"), "path": path.resolve().relative_to(state.version_dir.resolve()).as_posix(),
            "sha256": sha256(path), "bytes": path.stat().st_size, "stage": stage.id,
            "provider": prov_id, "provider_version": prov_version, "model": out.model, "seed": out.seed,
            "parents": parents, "licence": lic_summary, "created_at": now()}


def _outputs_intact(state: RunState, stage_id: str) -> bool:
    arts = [a for k, a in state.record["artifacts"].items() if k.startswith(stage_id + ":")]
    if not arts:
        return state.record["stages"].get(stage_id, {}).get("status") == "skipped"
    for a in arts:
        p = state.version_dir / a["path"]
        if not p.exists() or sha256(p) != a["sha256"]:
            return False
    return True


def _level(stages: list[Stage], record: dict) -> str:
    """Highest level reached without a gap. A skipped stage (e.g. no Godot here) ends the ladder:
    the asset is not called engine-verified, and 'exported' is then reported by its own flag."""
    level = "draft"
    for s in stages:
        if s.marks is None:
            continue
        if record["stages"].get(s.id, {}).get("status") != "completed":
            break
        if LEVELS.index(s.marks) > LEVELS.index(level):
            level = s.marks
    return level


def _ensure_gate(record: dict, stage: Stage) -> None:
    """Record a pending approval gate the first time the run reaches this stage.

    Gates that were never decided show up as pending so the Studio can list them
    (``asset approvals`` / `/approvals`) even before a run pauses on them.
    """
    if stage.approval and not any(a.get("stage_id") == stage.id for a in record.get("approvals", [])):
        set_approval(record, stage.id, stage.approval, PENDING)


def _report(reporter: Reporter, stages: list[Stage], rows: dict[str, dict], record: dict, stage: Stage,
            log: Path, registry: Registry) -> None:
    """Tell the reporter which stage starts, what came before it and what this run still has to do."""
    def status(s: Stage) -> str | None:
        return record["stages"].get(s.id, {}).get("status")

    live = [s for s in stages if not rows[s.id].get("skip_reason") and status(s) != "skipped"]
    at = live.index(stage)
    ahead, waits = [], False
    for s in live[at:]:
        if s is not stage:
            if s.approval == "before" and approval_state(record, s.id) != "approved":
                waits = True
                break
            ahead.append(rows[s.id])
        if s.approval == "after" and approval_state(record, s.id) != "approved":
            waits = True  # the run ends here until a person decides
            break
    parse = None if stage.builtin else registry.get(rows[stage.id]["provider"]).progress
    reporter.stage(rows[stage.id], [rows[s.id] for s in live[:at]], ahead, waits, log, parse)


REQUEST_GATE = "request"


def _held(stages: list[Stage], rows: list[dict], pipeline: Pipeline, record: dict) -> tuple[list[Stage], list[dict]]:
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


def run(library: Library, asset_id: str, version: str, pipeline: Pipeline, registry: Registry,
        cancelled: Callable[[], bool] = lambda: False, allow_remote: bool = False,
        log: Callable[[str], None] = print) -> dict:
    vdir = library.version_dir(asset_id, version)
    with FileLock(vdir / ".lock"):
        record = library.get_version(asset_id, version)
        state = RunState(library, record, vdir)
        params = record["params"]
        try:
            # Resuming past a gate: the opt-in given for this version still covers the remote
            # stages that already ran. One that still has to run needs a new opt-in.
            opted = any(a.get("what") == REMOTE_ALLOWED for a in record.get("approvals", []))
            stages, rows = plan(pipeline, params, registry, allow_remote or opted, record.get("approvals", []))
            unsent = [r["id"] for r in rows if r.get("remote") and not allow_remote
                      and record["stages"].get(r["id"], {}).get("status") not in ("completed", AWAITING_APPROVAL)]
            if unsent:
                raise PlanError(f"{', '.join(unsent)}: remote providers need --allow-remote for this run")
        except PlanError as e:
            record.update(status="failed", error=f"plan: {e}", ended_at=now())
            state.save()
            log(f"✗ cannot run: {e}")
            return record
        if record.get("requested_by"):
            stages, rows = _held(stages, rows, pipeline, record)
        record["plan"] = rows
        main_ref = pipeline.main_artifact
        if pipeline.follow_validate:     # a character's last model depends on the stages asked for
            main_ref = next((s.inputs["mesh"] for s in stages if s.id == "validate"), main_ref)
        record["main_artifact"] = main_ref
        record["status"] = "running"
        record["started_at"] = record.get("started_at") or now()
        record["error"] = None
        if allow_remote:
            record["approvals"].append({"what": REMOTE_ALLOWED, "at": now()})
        state.save()
        rows_by_id = {r["id"]: r for r in rows}
        failed = None

        def finish(status: str, error: str | None = None) -> dict:
            """Save what the version reached, whether it ended or paused at a gate."""
            record.update(status=status, error=error, ended_at=now(), level=_level(stages, record))
            main = record["artifacts"].get(main_ref)
            record["licence"] = main["licence"] if main else None
            record["exported"] = any(
                s.marks == "exported" and record["stages"].get(s.id, {}).get("status") == "completed" for s in stages)
            state.save()
            if reporter:
                reporter.close()
            return record

        def hold(stage: Stage, st: dict) -> dict:
            """Pause after a stage for consent of its outputs."""
            _ensure_gate(record, stage)
            log(f"⚸ {stage.id}: done, awaiting approval of outputs")
            result = finish(AWAITING_APPROVAL)
            # The level counts this stage's work; the gate only holds back what follows.
            st.update(status=AWAITING_APPROVAL, ended_at=now())
            state.save()
            return result

        reporter = Reporter.for_job(library.root)
        for stage in stages:
            st = record["stages"].setdefault(stage.id, {"status": "pending"})

            # A rejection is final for this version, however the run was started again.
            if stage.approval and approval_state(record, stage.id) == REJECTED:
                st.update(status="rejected", ended_at=now())
                log(f"✗ {stage.id}: rejected")
                failed = "rejected"
                break

            # A gate left waiting on a human decision: resume only continues
            # once it is approved or rejected.
            if st.get("status") == AWAITING_APPROVAL:
                decision = approval_state(record, stage.id)
                if decision == "approved" and stage.approval == "after":
                    # Outputs were already recorded; the gate is open.
                    st.update(status="completed", ended_at=now())
                    state.save()
                    log(f"✓ {stage.id}: approved, outputs already recorded")
                    continue
                if decision == "approved":
                    # "before" gate now open: fall through and run the stage.
                    pass
                else:
                    log(f"⚸ {stage.id}: awaiting approval")
                    return finish(AWAITING_APPROVAL)

            if st.get("status") in ("completed", "skipped") and _outputs_intact(state, stage.id):
                log(f"• {stage.id}: already done, outputs unchanged")
                continue
            if cancelled():
                failed = "cancelled"
                break
            row = rows_by_id[stage.id]
            if row.get("skip_reason"):
                st.update(status="skipped", reason=row["skip_reason"], ended_at=now())
                state.save()
                log(f"• {stage.id}: skipped ({row['skip_reason']})")
                continue

            # If an input-producing stage was skipped (e.g. an engine import check
            # whose engine is not installed), this stage cannot run. Optional stages
            # are skipped too; non-optional stages fail.
            unready = [src for src in (ref.split(":", 1)[0] for ref in stage.inputs.values())
                       if record["stages"].get(src, {}).get("status") == "skipped"]
            if unready:
                if stage.optional:
                    st.update(status="skipped", reason="inputs not ready: " + ", ".join(sorted(unready)),
                              ended_at=now())
                    state.save()
                    log(f"• {stage.id}: skipped (inputs not ready: {', '.join(sorted(unready))})")
                    continue
                st.update(status="failed", ended_at=now(),
                          error="inputs not ready: " + ", ".join(sorted(unready)))
                state.save()
                failed = f"{stage.id}: inputs not ready"
                break

            wanted = None
            if row.get("provider") and stage.capability:
                wanted = stage_cache.key(record, stage, row, registry.get(row["provider"]).licences)
            # A built-in run reuses nothing, but says how it made each stage, so that the workflow
            # edited from its version can.
            made_in = pipeline.cached and wanted and stage_cache.take(library, record, stage, wanted)
            if made_in:
                state.save()
                log(f"• {stage.id}: taken from {made_in}")
                if stage.approval == "after" and approval_state(record, stage.id) != "approved":
                    return hold(stage, record["stages"][stage.id])
                continue

            # Approval gate before running the stage.
            if stage.approval == "before":
                _ensure_gate(record, stage)
                if approval_state(record, stage.id) != "approved":
                    st.update(status=AWAITING_APPROVAL)
                    log(f"⚸ {stage.id}: awaiting approval before running")
                    return finish(AWAITING_APPROVAL)

            work = vdir / "stages" / stage.id
            if work.exists():
                shutil.rmtree(work)
            work.mkdir(parents=True)
            for k in [k for k in record["artifacts"] if k.startswith(stage.id + ":")]:
                del record["artifacts"][k]
            stage_log = work / "log.txt"
            attempts = 1 + (stage.retries if stage.idempotent else 0)
            for stale in ("cache", "cached", "from"):
                st.pop(stale, None)
            st.update(status="running", started_at=now(), attempts=0, error=None,
                      log=stage_log.relative_to(vdir).as_posix(), provider=row.get("provider"))
            state.save()
            log(f"▶ {stage.id}: {row.get('provider_name') or row.get('provider')}")
            if reporter:
                try:
                    _report(reporter, stages, rows_by_id, record, stage, stage_log, registry)
                except Exception as e:  # noqa: BLE001 - progress is extra; the run goes on without it
                    log(f"  no progress for {stage.id}: {e}")
            t0 = time.monotonic()
            for attempt in range(1, attempts + 1):
                st["attempts"] = attempt
                try:
                    inputs = {name: state.artifact_path(ref) for name, ref in stage.inputs.items()}
                    ctx = StageContext(stage.id, stage.capability or "builtin", work, inputs, stage.params,
                                       stage_log, cancelled, stage.timeout_s)
                    if stage.builtin:
                        out = stage.builtin(state, ctx)
                        _record_outputs(state, stage, "apollo", None, [], out)
                    else:
                        prov = registry.get(row["provider"])
                        out = prov.run(ctx)
                        _record_outputs(state, stage, prov.id, row.get("provider_version"), prov.licences, out)
                    st.update(status="completed", ended_at=now(), seconds=round(time.monotonic() - t0, 2),
                              metadata=_small(out.metadata))
                    if wanted:
                        st["cache"] = wanted
                    break
                except procs.Cancelled:
                    st.update(status="cancelled", ended_at=now())
                    failed = "cancelled"
                    break
                except Exception as e:  # noqa: BLE001 — every failure is recorded, then reported
                    with open(stage_log, "a", encoding="utf-8") as f:
                        f.write("\n" + traceback.format_exc())
                    st.update(status="failed", ended_at=now(), error=str(e), seconds=round(time.monotonic() - t0, 2))
                    if attempt < attempts and not cancelled():
                        log(f"  retrying {stage.id} ({attempt}/{attempts - 1}): {e}")
                        continue
                    log(f"✗ {stage.id}: {e}")
                    if not stage.optional:
                        failed = f"{stage.id}: {e}"
            state.save()
            if st["status"] == "completed":
                log(f"✓ {stage.id} ({st['seconds']}s)")
                # Approval gate after running: wait for consent of the outputs
                # before any dependent stage can start.
                if stage.approval == "after":
                    return hold(stage, st)
            if failed:
                break
        if failed in ("cancelled", "rejected"):
            finish(failed)
        elif failed:
            finish("failed", failed)
        else:
            finish("completed")
        log(f"{'✓' if record['status'] == 'completed' else '✗'} {asset_id} {version}: {record['status']}, level {record['level']}")
        return record


def _small(meta: dict | None) -> dict:
    """Keep stage metadata readable in version.json: drop big nested blobs."""
    if not meta:
        return {}
    out = {}
    for k, v in meta.items():
        text = repr(v)
        out[k] = v if len(text) <= 4000 else f"<{len(text)} chars; see the stage folder>"
    return out
