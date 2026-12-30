"""ComfyUI workflows a `comfy.run` node can run: API exports in `~/apollo/comfy/` (or `APOLLO_COMFY`)
and the project's `apollo/comfy/`, each run only after a person approved the file as it is.

A workflow runs in the person's ComfyUI with its custom nodes, outside Apollo's control: approving
one is approving what it names.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from tools.core import trust

_NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,60}$")
# Model files that can run code when loaded (SECURITY.md §5).
PICKLED = (".ckpt", ".pt", ".pth", ".bin", ".pkl", ".pickle")
MODELS = (".safetensors", ".gguf")
SIZE_LIMIT = 2_000_000


@dataclass
class ComfyWorkflow:
    name: str
    path: Path
    hash: str = ""
    nodes: dict[str, dict] = field(default_factory=dict)
    classes: list[str] = field(default_factory=list)
    models: list[str] = field(default_factory=list)
    problem: str = ""


WORKFLOWS: dict[str, ComfyWorkflow] = {}


def folders(project: Path | None) -> list[Path]:
    override = os.environ.get("APOLLO_COMFY")
    found = [Path(override).expanduser() if override else Path.home() / "apollo" / "comfy"]
    if project:
        found.append(project / "apollo" / "comfy")
    return found


def _check(data: object) -> dict[str, dict]:
    if isinstance(data, dict) and isinstance(data.get("nodes"), list):
        raise ValueError("this is ComfyUI's editor format; in ComfyUI use Export (API)")
    if not isinstance(data, dict) or not data:
        raise ValueError("not a ComfyUI API workflow")
    for nid, node in data.items():
        if not (isinstance(node, dict) and isinstance(node.get("class_type"), str)
                and isinstance(node.get("inputs"), dict)):
            raise ValueError(f"not a ComfyUI API workflow: node {nid} needs class_type and inputs")
    return data


def read(path: Path) -> ComfyWorkflow:
    """A workflow as its file stands now. What is wrong with it is in `problem`."""
    found = ComfyWorkflow(path.stem, path)
    try:
        if not _NAME.match(found.name):
            raise ValueError("name the file with a-z, 0-9, _ and -")
        if path.is_symlink():
            raise ValueError("the file is a link; put the workflow itself here")
        if path.stat().st_size > SIZE_LIMIT:
            raise ValueError(f"a workflow is at most {SIZE_LIMIT // 1_000_000} MB")
        content = path.read_bytes()
        found.hash = hashlib.sha256(content).hexdigest()
        nodes = _check(json.loads(content))
        files = sorted({v for node in nodes.values() for v in node["inputs"].values()
                        if isinstance(v, str) and v.lower().endswith(PICKLED + MODELS)})
        pickled = [f for f in files if f.lower().endswith(PICKLED)]
        if pickled:
            raise ValueError(f"only safetensors and GGUF models: {', '.join(pickled)}")
        found.nodes, found.models = nodes, files
        found.classes = sorted({node["class_type"] for node in nodes.values()})
    except (OSError, ValueError, RecursionError) as e:
        found.problem = str(e)
    return found


def load(project: Path | None) -> None:
    """Find the workflows. The person's own keeps a name, so a project cannot stand in for it."""
    WORKFLOWS.clear()
    for folder in folders(project):
        for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
            if path.stem not in WORKFLOWS:
                WORKFLOWS[path.stem] = read(path)


def approved(workflow: ComfyWorkflow) -> bool:
    return trust.approved(workflow.path, workflow.hash)


def approve(workflow: ComfyWorkflow, seen: str) -> None:
    """Record that a person approved the file with the hash they were shown."""
    if workflow.problem:
        raise ValueError(f"{workflow.name} cannot run: {workflow.problem}")
    if seen != workflow.hash:
        raise ValueError(f"{workflow.name} changed since you looked at it; look again")
    trust.record(workflow.path, workflow.hash)


def revoke(workflow: ComfyWorkflow) -> None:
    trust.forget(workflow.path)


def usable(name: str, wanted: str | None = None) -> ComfyWorkflow:
    """The approved workflow of this name, as its file is now. Raises ValueError otherwise."""
    listed = WORKFLOWS.get(name)
    if listed is None:
        raise ValueError(f"no ComfyUI workflow {name!r}: put {name}.json (Export (API) in ComfyUI) "
                         "in ~/apollo/comfy or the project's apollo/comfy")
    workflow = read(listed.path)
    if workflow.problem:
        raise ValueError(f"{name} cannot run: {workflow.problem}")
    if (wanted and workflow.hash != wanted) or not approved(workflow):
        raise ValueError(f"approve the ComfyUI workflow {name} on the Workflows page before it runs")
    return workflow


def describe(workflow: ComfyWorkflow) -> dict:
    return {"name": workflow.name, "path": str(workflow.path), "hash": workflow.hash,
            "classes": workflow.classes, "models": workflow.models,
            "approved": approved(workflow), "problem": workflow.problem}
