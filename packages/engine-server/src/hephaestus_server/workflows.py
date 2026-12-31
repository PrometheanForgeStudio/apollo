"""Two kinds of `apollo.workflow/1` file. The project's standard workflows, in `apollo/workflows/`,
are what a new asset starts from. An asset's own workflow is `workflow.json` in the asset's folder.

A file may be a draft that does not yet run; the pipeline says what is wrong with it. Running one
from the web imports files only from inside the project (`assets.files_under`).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from hephaestus_server import asset_runs
from hephaestus_server.host import Workspace, host
from hephaestus_server.ids import ASSET_ID, PARAM_LIMIT, check
from hephaestus_server.library_format import has_asset
from hephaestus_server.process import PipelineError, run_json, run_text
from hephaestus_server.runs import RunStore

ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,54}$")
INPUT = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
SIZE_LIMIT = 2_000_000    # a model's build scripts are in its graph
_writing = threading.Lock()


class Conflict(ValueError):
    """The saved file is not the one the writer last read."""


def folder(project: Workspace) -> Path:
    base = project.folder / host().home if project.folder else project.source_assets
    return base / "workflows"


def _file(project: Workspace, workflow_id: str) -> Path:
    return folder(project) / f"{check(ID, workflow_id, 'workflow id')}.workflow.json"


def listing(project: Workspace) -> list[dict]:
    found = []
    for path in sorted(folder(project).glob("*.workflow.json")):
        try:
            data = json.loads(path.read_text("utf-8"))
            workflow_id = path.name.removesuffix(".workflow.json")
            if not ID.fullmatch(workflow_id):
                continue
            found.append(
                {
                    "id": workflow_id,
                    "label": str(data.get("label") or workflow_id),
                    "nodes": len(data.get("nodes") or []),
                    "updated": path.stat().st_mtime,
                }
            )
        except (OSError, ValueError, AttributeError, TypeError):
            continue  # not a workflow: leave it alone
    return found


def types(project: Workspace) -> dict:
    return run_json(project, "workflow", "types")["types"]


def problem(project: Workspace, data: dict[str, Any]) -> str | None:
    """Why the graph would not run, or None."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "draft.json"
        path.write_text(_text(data), "utf-8")
        return run_json(project, "workflow", "validate", str(path))["problem"]


def plan(project: Workspace, data: dict[str, Any], allow_remote: bool) -> dict:
    """Which tool does each node, as `assets.plan` says it for a built-in pipeline."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "draft.json"
        path.write_text(_text(data), "utf-8")
        remote = ["--allow-remote"] if allow_remote else []
        try:
            return run_json(project, "workflow", "check", str(path), *remote)
        except PipelineError as exc:
            return {"ok": False, "error": str(exc)}


def _text(data: dict[str, Any]) -> str:
    text = json.dumps(data, indent=2) + "\n"
    if len(text) > SIZE_LIMIT:
        raise ValueError("That workflow is too large")
    return text


def read(project: Workspace, workflow_id: str) -> dict:
    path = _file(project, workflow_id)
    if not path.is_file():
        raise ValueError(f"No workflow {workflow_id}")
    raw = path.read_bytes()
    data = json.loads(raw)
    return {"workflow": data, "problem": problem(project, data), "revision": _revision(raw)}


def _revision(raw: bytes | None) -> str:
    """Which contents a file has. Empty when there is no file."""
    return "" if raw is None else hashlib.sha256(raw).hexdigest()


def _contents(path: Path) -> bytes | None:
    return path.read_bytes() if path.is_file() else None


def _replace(path: Path, data: dict[str, Any], base: str) -> str:
    """Write the graph over the file of revision `base`, and say what it is now."""
    text = _text(data)
    with _writing:
        if _revision(_contents(path)) != base:
            raise Conflict(
                "The saved workflow is not the one you read. "
                "Read it again and save with its revision."
            )
        _write(path, text)
        return _revision(_contents(path))


def save(
    project: Workspace, workflow_id: str, data: dict[str, Any], new: bool, base: str = ""
) -> dict:
    """`base` is the revision that was read; empty, there is to be no file yet."""
    path = _file(project, workflow_id)
    if data.get("schema") != host().workflow_schema:
        raise ValueError(f"A workflow's schema is {host().workflow_schema}")
    if new and path.exists():
        raise ValueError(f"There is already a workflow {workflow_id}")
    data = data | {"id": workflow_id}
    revision = _replace(path, data, base)
    return {"workflow": data, "problem": problem(project, data), "revision": revision}


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, part = tempfile.mkstemp(dir=path.parent, suffix=".part")
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        out.write(text)
    os.replace(part, path)


def own_id(asset_id: str) -> str:
    """What an asset's own workflow is called: its versions say `workflow-<this>`."""
    return re.sub(r"[^a-z0-9-]+", "-", asset_id.lower()).strip("-")[:55] or "asset"


def _own_file(project: Workspace, asset_id: str) -> Path:
    folder = project.library / check(ASSET_ID, asset_id, "asset id")
    if not has_asset(folder):
        raise ValueError(f"No asset {asset_id}")
    return folder / "workflow.json"


def of_asset(project: Workspace, asset_id: str, version: str | None = None) -> dict:
    """The asset's own workflow: what was saved on it, unless a later version was made some other
    way, whose graph it then is. With `version`, the graph that version was made from."""
    path = _own_file(project, asset_id)
    # Of the file, also when a version's graph is shown instead: saving writes over the file.
    raw = _contents(path)
    asset = asset_runs.show(project, asset_id)
    if not version:
        made = asset["versions_detail"]
        latest = made[-1] if made else None
        current = raw is not None and (
            latest is None
            or latest["pipeline"] == f"workflow-{own_id(asset_id)}"
            or path.stat().st_mtime
            > datetime.fromisoformat(latest["created_at"].replace("Z", "+00:00")).timestamp()
        )
        if not current:
            if latest is None:
                raise ValueError(f"{asset['name']} has no workflow yet")
            version = latest["version"]
    data = (
        asset_runs.version_workflow(project, asset_id, version)
        if version
        else json.loads(raw)
    )
    data = data | {"id": own_id(asset_id), "label": asset["name"]}
    return {"workflow": data, "problem": problem(project, data), "revision": _revision(raw)}


def asset_updated(project: Workspace, asset_id: str) -> float | None:
    """When the asset's own workflow was last saved. An open editor watches it."""
    path = _own_file(project, asset_id)
    return path.stat().st_mtime if path.is_file() else None


def save_of_asset(
    project: Workspace, asset_id: str, data: dict[str, Any], base: str = ""
) -> dict:
    path = _own_file(project, asset_id)
    if data.get("schema") != host().workflow_schema:
        raise ValueError(f"A workflow's schema is {host().workflow_schema}")
    data = data | {"id": own_id(asset_id)}
    revision = _replace(path, data, base)
    return {"workflow": data, "problem": problem(project, data), "revision": revision}


def delete(project: Workspace, workflow_id: str) -> None:
    """The file only: versions it made keep their own copy of the graph."""
    _file(project, workflow_id).unlink(missing_ok=True)


def templates(project: Workspace) -> list[dict]:
    """The library: what the pipeline package can write as a starting graph."""
    return run_json(project, "workflow", "templates")["templates"]


def template(project: Workspace, template_id: str, asset: dict[str, str]) -> dict:
    """`asset` is what the graph is for: its category, target and detail tier."""
    check(ID, template_id, "template id")
    about = [f"--{k}={check(ID, v, k)}" for k, v in asset.items() if v]
    return json.loads(run_text(project, "workflow", "template", template_id, *about))


def run(
    runs: RunStore,
    project: Workspace,
    workflow_id: str,
    asset_id: str,
    inputs: dict[str, str],
    until: str | None = None,
    allow_remote: bool = False,
) -> dict:
    path = _file(project, workflow_id)
    if not path.is_file():
        raise ValueError(f"No workflow {workflow_id}")
    return _start(runs, project, path, asset_id, inputs, until, allow_remote)


def run_of_asset(
    runs: RunStore,
    project: Workspace,
    asset_id: str,
    inputs: dict[str, str],
    until: str | None = None,
    allow_remote: bool = False,
) -> dict:
    path = _own_file(project, asset_id)
    if not path.is_file():
        raise ValueError("Save the asset's workflow first")
    return _start(runs, project, path, asset_id, inputs, until, allow_remote)


def _start(
    runs: RunStore,
    project: Workspace,
    path: Path,
    asset_id: str,
    inputs: dict[str, str],
    until: str | None,
    allow_remote: bool,
) -> dict:
    args = [
        "asset",
        "run",
        check(ASSET_ID, asset_id, "asset id"),
        f"--workflow={path}",
    ]
    for name, value in inputs.items():
        check(INPUT, name, "input name")
        if len(value) > PARAM_LIMIT:
            raise ValueError(f"{name} is too long")
        if value:
            args.append(f"--param={name}={value}")
    if until:
        args.append(f"--until={check(INPUT, until, 'node id')}")
    args += asset_runs.files_under(project)
    if allow_remote:
        args.append("--allow-remote")
    return runs.start(project, args, ["asset", "run"])


PACK = re.compile(r"^[a-z0-9][a-z0-9_-]{0,40}$")
HASH = re.compile(r"^[0-9a-f]{64}$")
COMFY = re.compile(r"^[a-z0-9][a-z0-9_-]{0,60}$")


def node_packs(project: Workspace) -> list[dict]:
    return run_json(project, "nodes", "list")["packs"]


def approve_pack(project: Workspace, name: str, seen: str) -> dict:
    """Record that a person approved the files of the hash they were shown."""
    check(PACK, name, "node pack")
    check(HASH, seen, "hash")
    return run_json(project, "nodes", "approve", name, f"--hash={seen}")["pack"]


def revoke_pack(project: Workspace, name: str) -> dict:
    check(PACK, name, "node pack")
    return run_json(project, "nodes", "revoke", name)["pack"]


def comfy_workflows(project: Workspace) -> list[dict]:
    return run_json(project, "comfy", "list")["workflows"]


def approve_comfy(project: Workspace, name: str, seen: str) -> dict:
    """Record that a person approved the file of the hash they were shown."""
    check(COMFY, name, "ComfyUI workflow")
    check(HASH, seen, "hash")
    return run_json(project, "comfy", "approve", name, f"--hash={seen}")["workflow"]


def revoke_comfy(project: Workspace, name: str) -> dict:
    check(COMFY, name, "ComfyUI workflow")
    return run_json(project, "comfy", "revoke", name)["workflow"]
