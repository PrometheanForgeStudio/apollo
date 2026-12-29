"""Taking files from an earlier version of the asset."""

from __future__ import annotations

import shutil
from pathlib import Path

from tools.core.licensing import LicenceRecord
from tools.core.pipeline import RunState, StageFailed
from tools.core.providers import StageContext


def stage_of(state: RunState, path: Path) -> str:
    """The stage that made the file connected to an input."""
    return next(a["stage"] for a in state.record["artifacts"].values() if state.version_dir / a["path"] == path)


def take(state: RunState, ctx: StageContext, version: str, wanted: dict, needed: tuple):
    """Copies of an earlier version's artifacts, with their licence records. The stages that made
    them are remembered too: the disclosure has to name them, though none runs again here."""
    old = state.library.get_version(state.record["asset_id"], version)
    root = state.library.version_dir(state.record["asset_id"], version)
    files, kinds, licences = {}, {}, []
    for name, ref in wanted.items():
        art = old["artifacts"].get(ref)
        if not art:
            if name in needed:
                raise StageFailed(f"{version} has no {ref} to start from")
            continue
        files[name] = ctx.work_dir / f"{name}{Path(art['path']).suffix}"
        shutil.copy2(root / art["path"], files[name])
        kinds[name] = art["kind"]
        licences += [LicenceRecord.from_dict(c) for c in (art.get("licence") or {}).get("components", [])]
    models = {a.get("provider"): a.get("model") for a in old["artifacts"].values() if a.get("model")}
    state.record["reused_plan"] = old.get("reused_plan", []) + [
        {**row, "model": models.get(row.get("provider"))} for row in old.get("plan", []) if row.get("provider")
    ]
    return old, files, kinds, licences
