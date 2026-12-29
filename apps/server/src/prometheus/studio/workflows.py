"""The workflows a project keeps: one `apollo.workflow/1` file each, in `apollo/workflows/`.

A file may be a draft that does not yet run; the pipeline says what is wrong with it. Running one
from the web imports files only from inside the project (`assets.files_under`).
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

from prometheus.studio import assets
from prometheus.studio.pipeline import run_json, run_text
from prometheus.studio.projects import HOME, Project
from prometheus.studio.runs import RunStore

SCHEMA = "apollo.workflow/1"
ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,54}$")
INPUT = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
SIZE_LIMIT = 2_000_000    # a model's build scripts are in its graph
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


def _text(data: dict[str, Any]) -> str:
    text = json.dumps(data, indent=2) + "\n"
    if len(text) > SIZE_LIMIT:
        raise ValueError("That workflow is too large")
    return text


def read(project: Project, workflow_id: str) -> dict:
    path = _file(project, workflow_id)
    if not path.is_file():
        raise ValueError(f"No workflow {workflow_id}")
    data = json.loads(path.read_text("utf-8"))
    return {"workflow": data, "problem": problem(project, data)}


def save(project: Project, workflow_id: str, data: dict[str, Any], new: bool) -> dict:
    path = _file(project, workflow_id)
    if data.get("schema") != SCHEMA:
        raise ValueError(f"A workflow's schema is {SCHEMA}")
    if new and path.exists():
        raise ValueError(f"There is already a workflow {workflow_id}")
    data = data | {"id": workflow_id}
    text = _text(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, part = tempfile.mkstemp(dir=path.parent, suffix=".part")
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        out.write(text)
    os.replace(part, path)
    return {"workflow": data, "problem": problem(project, data)}


def delete(project: Project, workflow_id: str) -> None:
    """The file only: versions it made keep their own copy of the graph."""
    _file(project, workflow_id).unlink(missing_ok=True)


def templates(project: Project) -> list[dict]:
    """The library: what the pipeline package can write as a starting graph."""
    return run_json(project, "workflow", "templates")["templates"]


def template(project: Project, template_id: str) -> dict:
    assets.check(ID, template_id, "template id")
    return json.loads(run_text(project, "workflow", "template", template_id))


def run(
    runs: RunStore,
    project: Project,
    workflow_id: str,
    asset_id: str,
    inputs: dict[str, str],
    until: str | None = None,
) -> dict:
    path = _file(project, workflow_id)
    if not path.is_file():
        raise ValueError(f"No workflow {workflow_id}")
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
    return runs.start(project, args, ["asset", "run"])
