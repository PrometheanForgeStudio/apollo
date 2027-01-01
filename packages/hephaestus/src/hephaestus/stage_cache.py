"""Take a workflow node's outputs from an earlier version of the asset that made them the same way.

A node's key covers what goes into it: the tool, its version and licences, Apollo's own code, the
settings, and each input's content and licence. Model weights and a tool's settings outside Apollo
are not seen, so `--no-cache` and `--node` make a node's outputs again.

Only nodes a tool runs are reused. A check or a package reads the asset as it is now, and importing a
file is a copy whose source may have changed.
"""

from __future__ import annotations

import copy
import functools
from importlib import import_module
import hashlib
import json
import shutil
from pathlib import Path

from hephaestus import app_plugins
from hephaestus import profile
from hephaestus.approvals import APPROVED, approval_state
from hephaestus.storage import sha256

ALL = "*"
"""In a version's `fresh` list: reuse nothing."""


@functools.lru_cache(maxsize=1)
def _code() -> str:
    """Changes when Apollo's pipeline code or scripts do."""
    digest = hashlib.sha256()
    for name in profile.current().code_packages:
        root = Path(next(iter(import_module(name).__path__)))
        for path in sorted(root.rglob("*.py")):
            digest.update(f"{name}/{path.relative_to(root).as_posix()}".encode() + b"\0" + path.read_bytes())
    for plugin in app_plugins.approved():  # their providers are pipeline code too
        if plugin.folder("models"):
            digest.update(f"{plugin.name}\0{plugin.hash}".encode())
    return digest.hexdigest()


def key(record: dict, stage, row: dict, licences: list) -> str | None:
    """The stage's key, or None when it is not one to reuse."""
    if not stage.capability or stage.capability == "source.import":
        return None
    inputs = {}
    for name, ref in stage.inputs.items():
        art = record["artifacts"].get(ref)
        if art is None:
            return None
        inputs[name] = [art["sha256"], art.get("licence")]
    data = {"code": _code(), "capability": stage.capability, "provider": row.get("provider"),
            "version": row.get("provider_version"), "licences": [lic.to_dict() for lic in licences],
            # A setting left out and one set to nothing are the same setting.
            "params": {k: v for k, v in stage.params.items() if v is not None}, "inputs": inputs,
            **({"each": stage.each} if stage.each else {}), **({"take": stage.take} if stage.take else {})}
    return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()


def _intact(version_dir: Path, artifacts: dict) -> bool:
    return bool(artifacts) and all((version_dir / a["path"]).is_file()
                                   and sha256(version_dir / a["path"]) == a["sha256"] for a in artifacts.values())


def take(library, record: dict, stage, wanted: str) -> str | None:
    """Copy the stage from the newest version that has it under `wanted`, into `record`. Returns
    that version, or None: nothing to reuse, or a gate in front of the stage nobody has passed."""
    if {ALL, stage.id} & set(record.get("fresh") or []):
        return None
    asset_id = record["asset_id"]
    found = []
    for version in reversed(library.get(asset_id)["versions"]):
        if version == record["version"]:
            continue
        try:
            old = library.get_version(asset_id, version)
        except (KeyError, ValueError, OSError):
            continue
        done = old["stages"].get(stage.id, {})
        # Outputs that wait for a person, or were approved, are whole; rejected ones are not reused.
        if done.get("cache") == wanted and done.get("status") in ("completed", "awaiting-approval"):
            found.append((version, old, done, approval_state(old, stage.id) == APPROVED))
    # Behind a gate, one a person approved comes before a newer one nobody has looked at.
    if stage.approval:
        found.sort(key=lambda f: not f[3])
    for version, old, done, passed in found:
        if stage.approval == "before" and not passed and approval_state(record, stage.id) != APPROVED:
            return None
        source = library.version_dir(asset_id, version)
        artifacts = {k: a for k, a in old["artifacts"].items() if k.startswith(stage.id + ":")}
        if not _intact(source, artifacts):
            continue
        target = library.version_dir(asset_id, record["version"]) / "stages" / stage.id
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(source / "stages" / stage.id, target)
        for k in [k for k in record["artifacts"] if k.startswith(stage.id + ":")]:
            del record["artifacts"][k]
        record["artifacts"].update(copy.deepcopy(artifacts))
        kept = copy.deepcopy(done)
        kept.pop("seconds", None)       # spent in the other version
        record["stages"][stage.id] = {**kept, "status": "completed", "from": version, "cached": True}
        if stage.approval and passed:
            record["approvals"] = [a for a in record["approvals"] if a.get("stage_id") != stage.id]
            record["approvals"] += [{**a, "from": version} for a in old["approvals"]
                                    if a.get("stage_id") == stage.id]
        return version
    return None
