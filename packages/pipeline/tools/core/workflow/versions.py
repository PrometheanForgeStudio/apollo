"""A version of Apollo's: the pipeline and graph it was made with, to run it again."""

from __future__ import annotations

import copy
from datetime import datetime
from pathlib import Path

from tools.core import build_scripts
from tools.core.pipeline import Pipeline
from tools.core.pipelines import get as builtin_pipeline
from tools.core.workflow.registry import NODE_TYPES
from tools.core.workflow.compiler import compile_workflow
from tools.core.workflow.schema import input_of
from tools.core.workflow.subgraphs import flatten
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
