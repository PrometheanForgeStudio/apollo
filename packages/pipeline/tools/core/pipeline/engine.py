"""Running a planned pipeline: gates, skips, reuse, attempts, and saving each transition."""

from __future__ import annotations

import dataclasses
import shutil
import time
import traceback
from pathlib import Path
from typing import Callable

from tools.core import procs, stage_cache
from tools.core.approvals import PENDING, REJECTED, approval_state, set_approval
from tools.core.assets import Library
from tools.core.pipeline import each
from tools.core.pipeline.model import Pipeline, PlanError, RunState, Stage
from tools.core.pipeline.planning import plan, with_request_gate
from tools.core.pipeline.records import level_reached, outputs_intact, readable_metadata, record_outputs
from tools.core.progress import Reporter
from tools.core.providers import Registry, StageContext, StageOutput
from tools.core.storage import FileLock, now

# Statuses a stage (and a version waiting on it) can be in while waiting on a
# human approval gate. They are *not* failures: the run pauses with exit 0 and
# `asset resume` continues once the gate is decided.
AWAITING_APPROVAL = "awaiting-approval"
REMOTE_ALLOWED = "remote providers allowed for this run"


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


def run(library: Library, asset_id: str, version: str, pipeline: Pipeline, registry: Registry,
        cancelled: Callable[[], bool] = lambda: False, allow_remote: bool = False,
        log: Callable[[str], None] = print) -> dict:
    vdir = library.version_dir(asset_id, version)
    with FileLock(vdir / ".lock"):
        record = library.get_version(asset_id, version)
        state = RunState(library, record, vdir)
        try:
            stages, rows = _plan_run(record, pipeline, registry, allow_remote)
        except PlanError as e:
            record.update(status="failed", error=f"plan: {e}", ended_at=now())
            state.save()
            log(f"✗ cannot run: {e}")
            return record
        return _Run(state, pipeline, registry, stages, rows, cancelled, allow_remote, log).run()


def _plan_run(record: dict, pipeline: Pipeline, registry: Registry,
              allow_remote: bool) -> tuple[list[Stage], list[dict]]:
    """The plan of this run, with the gate in front of a run somebody else asked for."""
    # Resuming past a gate: the opt-in given for this version still covers the remote
    # stages that already ran. One that still has to run needs a new opt-in.
    opted = any(a.get("what") == REMOTE_ALLOWED for a in record.get("approvals", []))
    stages, rows = plan(pipeline, record["params"], registry, allow_remote or opted, record.get("approvals", []))
    unsent = [r["id"] for r in rows if r.get("remote") and not allow_remote
              and record["stages"].get(r["id"], {}).get("status") not in ("completed", AWAITING_APPROVAL)]
    if unsent:
        raise PlanError(f"{', '.join(unsent)}: remote providers need --allow-remote for this run")
    if record.get("requested_by"):
        stages, rows = with_request_gate(stages, rows, pipeline, record)
    return stages, rows


class _Ended(Exception):
    """The run stops at this stage. `failed` says why, or `result` is the already saved record."""

    def __init__(self, failed: str | None = None, result: dict | None = None) -> None:
        super().__init__(failed)
        self.failed, self.result = failed, result


class _Run:
    """One run of a planned version."""

    def __init__(self, state: RunState, pipeline: Pipeline, registry: Registry, stages: list[Stage],
                 rows: list[dict], cancelled: Callable[[], bool], allow_remote: bool,
                 log: Callable[[str], None]) -> None:
        self.state, self.record, self.pipeline, self.registry = state, state.record, pipeline, registry
        self.stages, self.rows, self.cancelled, self.log = stages, rows, cancelled, log
        self.allow_remote = allow_remote
        self.rows_by_id = {r["id"]: r for r in rows}
        self.reporter: Reporter | None = None
        self.main_ref = pipeline.main_artifact
        if pipeline.follow_validate:     # a character's last model depends on the stages asked for
            self.main_ref = next((s.inputs["mesh"] for s in stages if s.id == "validate"), self.main_ref)

    def run(self) -> dict:
        record = self.record
        self._start()
        failed = None
        self.reporter = Reporter.for_job(self.state.library.root)
        try:
            for stage in self.stages:
                self._stage(stage)
        except _Ended as end:
            if end.result is not None:
                return end.result
            failed = end.failed
        if failed in ("cancelled", "rejected"):
            self._finish(failed)
        elif failed:
            self._finish("failed", failed)
        else:
            self._finish("completed")
        ok = "✓" if record["status"] == "completed" else "✗"
        self.log(f"{ok} {record['asset_id']} {record['version']}: {record['status']}, level {record['level']}")
        return record

    def _start(self) -> None:
        record = self.record
        record["plan"] = self.rows
        record["main_artifact"] = self.main_ref
        record["status"] = "running"
        record["started_at"] = record.get("started_at") or now()
        record["error"] = None
        if self.allow_remote:
            record["approvals"].append({"what": REMOTE_ALLOWED, "at": now()})
        self.state.save()

    def _finish(self, status: str, error: str | None = None) -> dict:
        """Save what the version reached, whether it ended or paused at a gate."""
        record = self.record
        record.update(status=status, error=error, ended_at=now(), level=level_reached(self.stages, record))
        main = record["artifacts"].get(self.main_ref)
        record["licence"] = main["licence"] if main else None
        record["exported"] = any(
            s.marks == "exported" and record["stages"].get(s.id, {}).get("status") == "completed" for s in self.stages)
        self.state.save()
        if self.reporter:
            self.reporter.close()
        return record

    def _wait(self) -> _Ended:
        return _Ended(result=self._finish(AWAITING_APPROVAL))

    def _hold(self, stage: Stage, st: dict) -> _Ended:
        """Pause after a stage for consent of its outputs."""
        _ensure_gate(self.record, stage)
        self.log(f"⚸ {stage.id}: done, awaiting approval of outputs")
        end = self._wait()
        # The level counts this stage's work; the gate only holds back what follows.
        st.update(status=AWAITING_APPROVAL, ended_at=now())
        self.state.save()
        return end

    def _stage(self, stage: Stage) -> None:
        """Bring one stage up to date. Raises _Ended when the run goes no further."""
        st = self.record["stages"].setdefault(stage.id, {"status": "pending"})
        if not self._pass_gate(stage, st):
            return
        if st.get("status") in ("completed", "skipped") and outputs_intact(self.state, stage.id):
            self.log(f"• {stage.id}: already done, outputs unchanged")
            return
        if self.cancelled():
            raise _Ended("cancelled")
        row = self.rows_by_id[stage.id]
        if row.get("skip_reason"):
            st.update(status="skipped", reason=row["skip_reason"], ended_at=now())
            self.state.save()
            self.log(f"• {stage.id}: skipped ({row['skip_reason']})")
            return
        if self._skip_unready(stage, st):
            return
        wanted = None
        if row.get("provider") and stage.capability:
            wanted = stage_cache.key(self.record, stage, row, self.registry.get(row["provider"]).licences)
        if wanted and self._reuse(stage, wanted):
            return

        # Approval gate before running the stage.
        if stage.approval == "before":
            _ensure_gate(self.record, stage)
            if approval_state(self.record, stage.id) != "approved":
                st.update(status=AWAITING_APPROVAL)
                self.log(f"⚸ {stage.id}: awaiting approval before running")
                raise self._wait()

        self._execute(stage, st, row, wanted)

    def _pass_gate(self, stage: Stage, st: dict) -> bool:
        """What people decided about this stage so far. False when there is nothing left to do."""
        # A rejection is final for this version, however the run was started again.
        if stage.approval and approval_state(self.record, stage.id) == REJECTED:
            st.update(status="rejected", ended_at=now())
            self.log(f"✗ {stage.id}: rejected")
            raise _Ended("rejected")

        # A gate left waiting on a human decision: resume only continues
        # once it is approved or rejected.
        if st.get("status") == AWAITING_APPROVAL:
            if approval_state(self.record, stage.id) != "approved":
                self.log(f"⚸ {stage.id}: awaiting approval")
                raise self._wait()
            if stage.approval == "after":
                # Outputs were already recorded; the gate is open.
                st.update(status="completed", ended_at=now())
                self.state.save()
                self.log(f"✓ {stage.id}: approved, outputs already recorded")
                return False
            # "before" gate now open: fall through and run the stage.
        return True

    def _skip_unready(self, stage: Stage, st: dict) -> bool:
        """If an input-producing stage was skipped (e.g. an engine import check whose engine is not
        installed), this stage cannot run. Optional stages are skipped too; non-optional stages fail."""
        unready = [src for src in (ref.split(":", 1)[0] for ref in stage.inputs.values())
                   if self.record["stages"].get(src, {}).get("status") == "skipped"]
        if not unready:
            return False
        why = "inputs not ready: " + ", ".join(sorted(unready))
        if stage.optional:
            st.update(status="skipped", reason=why, ended_at=now())
            self.state.save()
            self.log(f"• {stage.id}: skipped ({why})")
            return True
        st.update(status="failed", ended_at=now(), error=why)
        self.state.save()
        raise _Ended(f"{stage.id}: inputs not ready")

    def _reuse(self, stage: Stage, wanted: str) -> bool:
        """Take the stage from an earlier version that made it the same way. A built-in run reuses
        nothing, but says how it made each stage, so that the workflow edited from its version can."""
        made_in = self.pipeline.cached and stage_cache.take(self.state.library, self.record, stage, wanted)
        if not made_in:
            return False
        self.state.save()
        self.log(f"• {stage.id}: taken from {made_in}")
        if stage.approval == "after" and approval_state(self.record, stage.id) != "approved":
            raise self._hold(stage, self.record["stages"][stage.id])
        return True

    def _fresh_folder(self, stage: Stage) -> Path:
        work = self.state.version_dir / "stages" / stage.id
        if work.exists():
            shutil.rmtree(work)
        work.mkdir(parents=True)
        for k in [k for k in self.record["artifacts"] if k.startswith(stage.id + ":")]:
            del self.record["artifacts"][k]
        return work

    def _execute(self, stage: Stage, st: dict, row: dict, wanted: str | None) -> None:
        work = self._fresh_folder(stage)
        stage_log = work / "log.txt"
        for stale in ("cache", "cached", "from"):
            st.pop(stale, None)
        st.update(status="running", started_at=now(), attempts=0, error=None,
                  log=stage_log.relative_to(self.state.version_dir).as_posix(), provider=row.get("provider"))
        self.state.save()
        self.log(f"▶ {stage.id}: {row.get('provider_name') or row.get('provider')}")
        if self.reporter:
            try:
                _report(self.reporter, self.stages, self.rows_by_id, self.record, stage, stage_log, self.registry)
            except Exception as e:  # noqa: BLE001 - progress is extra; the run goes on without it
                self.log(f"  no progress for {stage.id}: {e}")
        failed = self._attempt(stage, st, row, wanted, work, stage_log)
        self.state.save()
        if st["status"] == "completed":
            self.log(f"✓ {stage.id} ({st['seconds']}s)")
            # Approval gate after running: wait for consent of the outputs
            # before any dependent stage can start.
            if stage.approval == "after":
                raise self._hold(stage, st)
        if failed:
            raise _Ended(failed)

    def _attempt(self, stage: Stage, st: dict, row: dict, wanted: str | None, work: Path,
                 stage_log: Path) -> str | None:
        """Do the stage, retrying when it may. Returns why the run has to stop, or None."""
        state = self.state
        attempts = 1 + (stage.retries if stage.idempotent else 0)
        t0 = time.monotonic()
        for attempt in range(1, attempts + 1):
            st["attempts"] = attempt
            try:
                inputs = {name: state.artifact_path(ref) for name, ref in stage.inputs.items()}
                ctx = StageContext(stage.id, stage.capability or "builtin", work, inputs, dict(stage.params),
                                   stage_log, self.cancelled, stage.timeout_s)
                prov = None if stage.builtin else self.registry.get(row["provider"])
                for port, number in stage.take.items():
                    ctx.inputs[port] = each.one(ctx, port, number)

                def once(given: StageContext) -> StageOutput:
                    held, params = dict(given.inputs), dict(given.params)
                    for name, around in stage.wired.items():   # text a wire gives, put where the setting says
                        params[name] = around.replace("{}", held.pop(name).read_text(encoding="utf-8").strip())
                    given = dataclasses.replace(given, inputs=held, params=params)
                    return stage.builtin(state, given) if stage.builtin else prov.run(given)

                out = each.run(ctx, stage.each, once) if stage.each else once(ctx)
                if stage.builtin:
                    record_outputs(state, stage, "apollo", None, [], out)
                else:
                    record_outputs(state, stage, prov.id, row.get("provider_version"), prov.licences, out)
                st.update(status="completed", ended_at=now(), seconds=round(time.monotonic() - t0, 2),
                          metadata=readable_metadata(out.metadata))
                if wanted:
                    st["cache"] = wanted
                return None
            except procs.Cancelled:
                st.update(status="cancelled", ended_at=now())
                return "cancelled"
            except Exception as e:  # noqa: BLE001 — every failure is recorded, then reported
                with open(stage_log, "a", encoding="utf-8") as f:
                    f.write("\n" + traceback.format_exc())
                st.update(status="failed", ended_at=now(), error=str(e), seconds=round(time.monotonic() - t0, 2))
                if attempt < attempts and not self.cancelled():
                    self.log(f"  retrying {stage.id} ({attempt}/{attempts - 1}): {e}")
                    continue
                self.log(f"✗ {stage.id}: {e}")
                return None if stage.optional else f"{stage.id}: {e}"
