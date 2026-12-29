"""What a stage leaves in the version's record: its artifacts, the level reached, its metadata."""

from __future__ import annotations

from pathlib import Path

from tools.core.assets import LEVELS
from tools.core.licensing import LicenceRecord, combine
from tools.core.pipeline.model import RunState, Stage, StageFailed
from tools.core.providers import StageOutput
from tools.core.storage import now, sha256


def record_outputs(state: RunState, stage: Stage, prov_id: str, prov_version: str | None,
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


def outputs_intact(state: RunState, stage_id: str) -> bool:
    arts = [a for k, a in state.record["artifacts"].items() if k.startswith(stage_id + ":")]
    if not arts:
        return state.record["stages"].get(stage_id, {}).get("status") == "skipped"
    for a in arts:
        p = state.version_dir / a["path"]
        if not p.exists() or sha256(p) != a["sha256"]:
            return False
    return True


def level_reached(stages: list[Stage], record: dict) -> str:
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


def readable_metadata(meta: dict | None) -> dict:
    """Keep stage metadata readable in version.json: drop big nested blobs."""
    if not meta:
        return {}
    out = {}
    for k, v in meta.items():
        text = repr(v)
        out[k] = v if len(text) <= 4000 else f"<{len(text)} chars; see the stage folder>"
    return out
