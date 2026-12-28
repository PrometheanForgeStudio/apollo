"""Run again from a stage: a new version that keeps an earlier version's stages before it.

The kept stages' files, licence records and approvals are copied, so the engine finds them done
and runs only the rest. Nothing is kept that would not be made the same way today: a changed file
or changed settings of a kept stage refuse the run and say where to start instead.
"""

from __future__ import annotations

import copy
import json
import shutil

from tools.core.approvals import APPROVED, approval_state
from tools.core.assets import Library
from tools.core.pipeline import AWAITING_APPROVAL, Pipeline, RunState, _outputs_intact, plan
from tools.core.providers import Registry

_MADE_THE_SAME = ("capability", "provider", "params", "inputs")


def kept_stages(library: Library, asset_id: str, parent: str, from_stage: str, pipeline: Pipeline,
                params: dict, registry: Registry) -> list[str]:
    """The stages of `parent` a run from `from_stage` keeps. Raises ValueError with why it can't."""
    old = library.get_version(asset_id, parent)
    if old["pipeline"] != pipeline.id:
        raise ValueError(f"{parent} was made by {old['pipeline']}, not {pipeline.id}")
    if old["status"] == "running" and not library.interrupted(asset_id, parent):
        raise ValueError(f"{parent} is still running")
    # Remote providers are allowed here because nothing runs yet; the run asks again.
    stages, rows = plan(pipeline, dict(params), registry, allow_remote=True)
    ids = [s.id for s in stages]
    if from_stage not in ids:
        raise ValueError(f"{pipeline.id} has no stage {from_stage} with these settings")
    state = RunState(library, old, library.version_dir(asset_id, parent))
    before = {row["id"]: row for row in old.get("plan", [])}
    kept = []
    for stage, row in zip(stages[:ids.index(from_stage)], rows):
        status = old["stages"].get(stage.id, {}).get("status")
        passed = stage.approval and approval_state(old, stage.id) == APPROVED
        done = status == "completed" or (status == AWAITING_APPROVAL and stage.approval == "after" and passed)
        if not done:
            if stage.optional:
                continue            # it gets another chance
            raise ValueError(f"{stage.id} did not finish in {parent}: start from it or from a stage before it")
        was = before.get(stage.id, {})
        now = json.loads(json.dumps(row))        # as a manifest would hold it
        if any(was.get(key) != now.get(key) for key in _MADE_THE_SAME):
            raise ValueError(f"the settings of {stage.id} are not those of {parent}: run from {stage.id}")
        if not _outputs_intact(state, stage.id):
            raise ValueError(f"files of {stage.id} in {parent} changed or are gone: run from {stage.id}")
        kept.append(stage.id)
    return kept


def keep(library: Library, asset_id: str, parent: str, record: dict, kept: list[str]) -> None:
    """Copy the `kept` stages of `parent` into the new version `record`, and save it."""
    old = library.get_version(asset_id, parent)
    source = library.version_dir(asset_id, parent)
    target = library.version_dir(asset_id, record["version"])
    for stage_id in kept:
        shutil.copytree(source / "stages" / stage_id, target / "stages" / stage_id, dirs_exist_ok=True)
        stage = copy.deepcopy(old["stages"][stage_id])
        # Its time was spent in the other version.
        stage.pop("seconds", None)
        record["stages"][stage_id] = {**stage, "status": "completed", "from": parent}
        record["artifacts"].update({key: copy.deepcopy(art) for key, art in old["artifacts"].items()
                                    if key.startswith(stage_id + ":")})
    record["approvals"] += [{**a, "from": parent} for a in old.get("approvals", []) if a.get("stage_id") in kept]
    folders = tuple(f"stages/{stage_id}/" for stage_id in kept)
    for key in ("validation", "engine_validation"):
        if str((old.get(key) or {}).get("report", "")).startswith(folders):
            record[key] = old[key]
    if "base" in kept and old.get("reused_plan"):
        record["reused_plan"] = old["reused_plan"]
    library.save_version(record)
