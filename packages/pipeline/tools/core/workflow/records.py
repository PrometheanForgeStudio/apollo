"""A workflow run's record: its parameters, its stages and what later runs may reuse."""

from __future__ import annotations

from tools.core.storage import FileLock, Locked
from tools.core.workflow.registry import NODE_TYPES
from tools.core.workflow.compiler import DECLARED
from tools.core.workflow.node_type import CUSTOM
from tools.core.workflow.packs import stages_of
from tools.core.workflow.schema import check_data, input_of
from tools.core.workflow.subgraphs import every_node, flatten
from tools.core.workflow.valued import split


def run_params(data: dict, carried: dict, given: dict, asset: dict) -> dict:
    """A workflow run's parameters: what names the run, and the workflow's inputs. Its other
    settings are in the file."""
    inputs = data.get("inputs") or {}
    extra = sorted(k for k in given if k not in ("engine", "name", "seed", *inputs) and not k.startswith("provider."))
    if extra:
        takes = f" It takes: {', '.join(inputs)}." if inputs else ""
        raise ValueError(f"{', '.join(extra)}: a workflow's settings are in its file.{takes}")
    carried = dict(carried)
    for node in every_node(data):
        written = node.get("params") or {}
        path = input_of(written.get("path"))
        if path in given and given[path] != carried.get(path):
            for name in DECLARED:  # said about the earlier file
                carried.pop(input_of(written.get(name)), None)
    params = {**carried, **given}
    params.setdefault("name", asset["name"])
    params.setdefault("engine", asset.get("engine", "godot"))
    return params


def node_stages(data: dict, nid: str) -> list[str]:
    """The stage ids a node becomes."""
    flat = flatten(data)
    if nid in flat.members:
        return [stage for inner in flat.members[nid] for stage in node_stages(flat.data, inner)]
    data = flat.data
    kind = next((n.get("type") for n in data.get("nodes", []) if n.get("id") == nid), None)
    known = NODE_TYPES.get(str(kind))
    if known and known.stage_ids:
        return list(known.stage_ids)
    if known and known.value:
        return []
    if str(kind).startswith(CUSTOM):
        return [stages_of(*split(*check_data(data))[:3])[nid]]
    return [nid]


def last_seed(library, asset_id: str, pipeline_id: str) -> object:
    """The seed of the newest version this workflow made, so that running it again gives the same."""
    for version in reversed(library.get(asset_id)["versions"]):
        try:
            record = library.get_version(asset_id, version)
        except (KeyError, ValueError, OSError):
            continue
        if record.get("pipeline") == pipeline_id and record["params"].get("seed") is not None:
            return record["params"]["seed"]
    return None


def forget(library, asset_id: str, stage: str) -> int:
    """Stop later runs from reusing what `stage` made so far. No file or result is touched; a
    version that is running is left as it is. Returns how many versions were changed."""
    changed = 0
    for version in library.get(asset_id)["versions"]:
        try:
            with FileLock(library.version_dir(asset_id, version) / ".lock"):
                record = library.get_version(asset_id, version)
                if record["stages"].get(stage, {}).pop("cache", None):
                    library.save_version(record)
                    changed += 1
        except (KeyError, ValueError, OSError, Locked):
            continue
    return changed
