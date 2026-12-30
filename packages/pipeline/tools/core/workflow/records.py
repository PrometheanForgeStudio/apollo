"""A version's record and its graph: how it was made, and how to run it again."""

from __future__ import annotations

import copy
from datetime import datetime
from pathlib import Path

from tools.core import build_scripts
from tools.core.pipeline import Pipeline
from tools.core.pipelines import get as builtin_pipeline
from tools.core.storage import FileLock, Locked
from tools.core.workflow.catalog import NODE_TYPES
from tools.core.workflow.compiler import DECLARED, compile_workflow
from tools.core.workflow.node_type import CUSTOM
from tools.core.workflow.packs import stages_of
from tools.core.workflow.schema import check_data, input_of
from tools.core.workflow.subgraphs import every_node, flatten
from tools.core.workflow.valued import split
from tools.core.workflow.writing import export


def pipeline_of(record: dict) -> Pipeline:
    """The pipeline a version was made with: its own workflow, or a built-in one."""
    if record.get("workflow"):
        return compile_workflow(record["workflow"], record.get("until"))
    return builtin_pipeline(record["pipeline"])


def scripted(record: dict, asset_dir: Path) -> dict | None:
    """The graph of a model that build scripts made and an import brought in: a node for each
    script, then what the import does with a model. None when no script made it."""
    params = record["params"]
    copied = record["artifacts"].get("source:mesh")
    if record["pipeline"] != "copy-3d" or params.get("from_asset") or not params.get("path") or not copied:
        return None
    path = Path(str(params["path"]))
    handed = ("apollo", "incoming") in zip(path.parts, path.parts[1:])
    made = None
    if handed and record.get("created_at"):
        made = datetime.fromisoformat(record["created_at"].replace("Z", "+00:00")).timestamp() + 1
    history = build_scripts.history(asset_dir, copied.get("sha256", ""), made)
    if history is None:
        return None
    data = export(builtin_pipeline("copy-3d"), dict(params))
    nodes, edges = [], []

    def add(nid: str, kind: str, params: dict, **more) -> str:
        nodes.append({"id": nid, "type": kind, "params": params, **more})
        return nid

    def wire(source: str, out: str, target: str, port: str) -> None:
        edges.append(
            {
                "id": f"{source}-{target}-{port}",
                "source": source,
                "sourcePort": out,
                "target": target,
                "targetPort": port,
            }
        )

    start = None if history["start"] == "new" else add("base", "version.edit", {"version": history["start"]})
    last = None
    for n, (title, code) in enumerate(history["steps"], 1):
        step = add("build" if n == 1 else f"build-{n}", "mesh.build", {"script": code}, title=title, approval="before")
        if last:
            wire(last, "scene", step, "scene")
        elif start:
            wire(start, "mesh", step, "mesh")
        last = step
    base = params.get("base_version")
    before = (start if base == history["start"] else add("before", "version.edit", {"version": base})) if base else None
    for edge in data["edges"]:
        if edge["source"] != "source":
            edges.append(edge)
        elif edge["sourcePort"] == "mesh":
            wire(last, "mesh", edge["target"], edge["targetPort"])
        else:
            wire(before, "mesh", edge["target"], edge["targetPort"])
    nodes += [n for n in data["nodes"] if n["id"] != "source"]
    for i, node in enumerate(nodes):
        node["position"] = {"x": 260 * i, "y": 0}
    data.update(nodes=nodes, edges=edges)
    data.pop("inputs", None)  # the file the import asked for is what the scripts make now
    if str(data.get("main", "")).startswith("source:"):
        data["main"] = f"{last}:mesh"
    compile_workflow(data)
    return data


def graph_of(record: dict, asset_dir: Path | None = None) -> dict:
    """The graph a version was made from: its workflow, or what its built-in pipeline builds. Kept
    in the version's record; written again for a version made before that was done."""
    kept = record.get("workflow") or record.get("graph")
    if not kept and asset_dir:
        kept = scripted(record, asset_dir)
    return kept or export(builtin_pipeline(record["pipeline"]), dict(record["params"]))


def editable(record: dict, version_dir: Path) -> dict:
    """A version's graph to change and run again: as it ran, with what was given for the run, its
    seed, and each imported file read from the version's own copy, which outlives the original."""
    data = copy.deepcopy(graph_of(record, version_dir.parent))
    params = record["params"]
    for name, spec in (data.get("inputs") or {}).items():
        if params.get(name) not in (None, ""):
            spec["default"] = params[name]
    used = flatten(data).written  # a node of a subgraph is found where the subgraph writes it
    uses: dict[int, int] = {}
    for node in used.values():
        uses[id(node)] = uses.get(id(node), 0) + 1
    for nid, node in used.items():
        kind = NODE_TYPES[node["type"]]
        written = node.get("params") or {}
        # A node left to the run's seed would take another one in a new workflow.
        if (
            record.get("workflow")
            and "seed" in kind.params
            and "seed" not in written
            and params.get("seed") is not None
        ):
            written["seed"] = int(params["seed"]) + written.pop("seed_offset", 0)
            node["params"] = written
        if "path" not in written or uses[id(node)] > 1:
            continue
        # An import keeps its copy as `source`; a copied model is its `mesh`.
        copied = record["artifacts"].get(f"{nid}:{'mesh' if node['type'] == 'mesh.copy' else 'source'}")
        if not copied or not (version_dir / copied["path"]).is_file():
            continue
        path = str((version_dir / copied["path"]).resolve())
        source = input_of(written["path"])
        if source:
            data["inputs"][source]["default"] = path
        else:
            written["path"] = path
    return data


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
