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

from prometheus.studio import assets
from prometheus.studio.library_format import has_asset
from prometheus.studio.pipeline import PipelineError, run_json, run_text
from prometheus.studio.projects import HOME, Project
from prometheus.studio.runs import RunStore

SCHEMA = "apollo.workflow/1"
ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,54}$")
INPUT = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
SIZE_LIMIT = 2_000_000    # a model's build scripts are in its graph
_writing = threading.Lock()


class Conflict(ValueError):
    """The saved file is not the one the writer last read."""


def folder(project: Project) -> Path:
    base = project.folder / HOME if project.folder else project.source_assets
    return base / "workflows"


def _file(project: Project, workflow_id: str) -> Path:
    return folder(project) / f"{assets.check(ID, workflow_id, 'workflow id')}.workflow.json"


def listing(project: Project) -> list[dict]:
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


def types(project: Project) -> dict:
    return run_json(project, "workflow", "types")["types"]


def problem(project: Project, data: dict[str, Any]) -> str | None:
    """Why the graph would not run, or None."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "draft.json"
        path.write_text(_text(data), "utf-8")
        return run_json(project, "workflow", "validate", str(path))["problem"]


def plan(project: Project, data: dict[str, Any], allow_remote: bool) -> dict:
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


def read(project: Project, workflow_id: str) -> dict:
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
    project: Project, workflow_id: str, data: dict[str, Any], new: bool, base: str = ""
) -> dict:
    """`base` is the revision that was read; empty, there is to be no file yet."""
    path = _file(project, workflow_id)
    if data.get("schema") != SCHEMA:
        raise ValueError(f"A workflow's schema is {SCHEMA}")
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


def _own_file(project: Project, asset_id: str) -> Path:
    folder = project.library / assets.check(assets.ASSET_ID, asset_id, "asset id")
    if not has_asset(folder):
        raise ValueError(f"No asset {asset_id}")
    return folder / "workflow.json"


def of_asset(project: Project, asset_id: str, version: str | None = None) -> dict:
    """The asset's own workflow: what was saved on it, unless a later version was made some other
    way, whose graph it then is. With `version`, the graph that version was made from."""
    path = _own_file(project, asset_id)
    # Of the file, also when a version's graph is shown instead: saving writes over the file.
    raw = _contents(path)
    asset = assets.show(project, asset_id)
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
        assets.version_workflow(project, asset_id, version)
        if version
        else json.loads(raw)
    )
    data = data | {"id": own_id(asset_id), "label": asset["name"]}
    return {"workflow": data, "problem": problem(project, data), "revision": _revision(raw)}


def asset_updated(project: Project, asset_id: str) -> float | None:
    """When the asset's own workflow was last saved. An open editor watches it."""
    path = _own_file(project, asset_id)
    return path.stat().st_mtime if path.is_file() else None


def save_of_asset(
    project: Project, asset_id: str, data: dict[str, Any], base: str = ""
) -> dict:
    path = _own_file(project, asset_id)
    if data.get("schema") != SCHEMA:
        raise ValueError(f"A workflow's schema is {SCHEMA}")
    data = data | {"id": own_id(asset_id)}
    revision = _replace(path, data, base)
    return {"workflow": data, "problem": problem(project, data), "revision": revision}


def delete(project: Project, workflow_id: str) -> None:
    """The file only: versions it made keep their own copy of the graph."""
    _file(project, workflow_id).unlink(missing_ok=True)


def templates(project: Project) -> list[dict]:
    """The library: what the pipeline package can write as a starting graph."""
    return run_json(project, "workflow", "templates")["templates"]


def template(project: Project, template_id: str, asset: dict[str, str]) -> dict:
    """`asset` is what the graph is for: its category, target and detail tier."""
    assets.check(ID, template_id, "template id")
    about = [f"--{k}={assets.check(ID, v, k)}" for k, v in asset.items() if v]
    return json.loads(run_text(project, "workflow", "template", template_id, *about))


def run(
    runs: RunStore,
    project: Project,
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
    project: Project,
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
    project: Project,
    path: Path,
    asset_id: str,
    inputs: dict[str, str],
    until: str | None,
    allow_remote: bool,
) -> dict:
    args = [
        "asset",
        "run",
        assets.check(assets.ASSET_ID, asset_id, "asset id"),
        f"--workflow={path}",
    ]
    for name, value in inputs.items():
        assets.check(INPUT, name, "input name")
        if len(value) > assets.PARAM_LIMIT:
            raise ValueError(f"{name} is too long")
        if value:
            args.append(f"--param={name}={value}")
    if until:
        args.append(f"--until={assets.check(INPUT, until, 'node id')}")
    args += assets.files_under(project)
    if allow_remote:
        args.append("--allow-remote")
    return runs.start(project, args, ["asset", "run"])


PACK = re.compile(r"^[a-z0-9][a-z0-9_-]{0,40}$")
HASH = re.compile(r"^[0-9a-f]{64}$")
COMFY = re.compile(r"^[a-z0-9][a-z0-9_-]{0,60}$")


def node_packs(project: Project) -> list[dict]:
    return run_json(project, "nodes", "list")["packs"]


def approve_pack(project: Project, name: str, seen: str) -> dict:
    """Record that a person approved the files of the hash they were shown."""
    assets.check(PACK, name, "node pack")
    assets.check(HASH, seen, "hash")
    return run_json(project, "nodes", "approve", name, f"--hash={seen}")["pack"]


def revoke_pack(project: Project, name: str) -> dict:
    assets.check(PACK, name, "node pack")
    return run_json(project, "nodes", "revoke", name)["pack"]


def comfy_workflows(project: Project) -> list[dict]:
    return run_json(project, "comfy", "list")["workflows"]


def approve_comfy(project: Project, name: str, seen: str) -> dict:
    """Record that a person approved the file of the hash they were shown."""
    assets.check(COMFY, name, "ComfyUI workflow")
    assets.check(HASH, seen, "hash")
    return run_json(project, "comfy", "approve", name, f"--hash={seen}")["workflow"]


def revoke_comfy(project: Project, name: str) -> dict:
    assets.check(COMFY, name, "ComfyUI workflow")
    return run_json(project, "comfy", "revoke", name)["workflow"]
