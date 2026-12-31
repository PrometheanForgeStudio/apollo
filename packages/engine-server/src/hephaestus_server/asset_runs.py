"""Planning, starting and carrying on pipeline and command runs."""

from pathlib import Path
from statistics import median
from typing import Any

from hephaestus_server import commands
from hephaestus_server.host import Workspace
from hephaestus_server.ids import (
    ASSET_ID,
    PARAM,
    PARAM_LIMIT,
    PIPELINE,
    STAGE,
    VERSION,
    check,
)
from hephaestus_server.library_format import version_records
from hephaestus_server.process import PipelineError, run_json, run_text
from hephaestus_server.runs import RunStore


def show(project: Workspace, asset_id: str, version: str | None = None) -> dict:
    args = ["asset", "show", check(ASSET_ID, asset_id, "asset id")]
    if version:
        args.append(f"--version={check(VERSION, version, 'version')}")
    return run_json(project, *args)


def param_args(params: dict[str, Any]) -> list[str]:
    args: list[str] = []
    for name, value in params.items():
        check(PARAM, name, "parameter name")
        if value is None or value == "":
            continue
        text = str(value).lower() if isinstance(value, bool) else str(value)
        if len(text) > PARAM_LIMIT:
            raise ValueError(f"{name} is too long")
        args.append(f"--param={name}={text}")
    return args


def past_minutes(project: Workspace, pipeline: str) -> dict | None:
    """How long this pipeline took in this library: the middle run, the shortest and the longest.
    Only the stages' own time counts, not the wait for a person at an approval. None until three
    versions have finished; nothing is guessed."""
    took = []
    for record in version_records(project.library):
        if record.get("pipeline") != pipeline or record.get("status") != "completed":
            continue
        if any(s.get("from") for s in record["stages"].values()):
            continue  # run from a stage: only part of the work was done here
        if record.get("until"):
            continue  # stopped at a node on purpose
        seconds = [s["seconds"] for s in record["stages"].values() if s.get("seconds") is not None]
        if seconds:
            took.append(sum(seconds) / 60)
    took.sort()
    if len(took) < 3:
        return None
    return {
        "runs": len(took),
        "typical": round(median(took), 1),
        "shortest": round(took[0], 1),
        "longest": round(took[-1], 1),
    }


def plan(project: Workspace, pipeline: str, params: dict[str, Any]) -> dict:
    """A plan that can't run comes back as {ok: false, error}, not as an exception."""
    check(PIPELINE, pipeline, "pipeline")
    try:
        return run_json(project, "pipeline", "plan", pipeline, *param_args(params))
    except PipelineError as exc:
        return {"ok": False, "error": str(exc)}


def start_run(
    runs: RunStore,
    project: Workspace,
    asset_id: str,
    pipeline: str,
    params: dict[str, Any],
    from_version: str | None = None,
    allow_remote: bool = False,
    asked_by: str | None = None,
    from_stage: str | None = None,
    until: str | None = None,
    node: str | None = None,
) -> dict:
    args = [
        "asset",
        "run",
        check(ASSET_ID, asset_id, "asset id"),
        f"--pipeline={check(PIPELINE, pipeline, 'pipeline')}",
        *param_args(params),
    ]
    if from_version:
        args.append(f"--from-version={check(VERSION, from_version, 'version')}")
    if from_stage:
        args.append(f"--from-stage={check(STAGE, from_stage, 'stage')}")
    if until:
        args.append(f"--until={check(STAGE, until, 'node')}")
    if node:
        args.append(f"--node={check(STAGE, node, 'node')}")
    if pipeline.startswith("workflow-"):
        args += files_under(project)
    if allow_remote:
        args.append("--allow-remote")
    if asked_by:
        args.append(f"--asked-by={asked_by}")
    return runs.start(project, args, ["asset", "run"])


AGENT_REFUSED = ("brushes", "parts", "addon_inputs")
"""Parameters that can name files anywhere on this machine."""


def ask_run(
    runs: RunStore,
    project: Workspace,
    asset_id: str,
    pipeline: str,
    params: dict[str, Any],
    by: str,
) -> dict:
    """Queue a run for an agent. Nothing happens until a person approves it, and the files it
    may name are the project's own."""
    pipelines = run_json(project, "pipeline", "list")
    pipelines = pipelines["pipelines"] if isinstance(pipelines, dict) else pipelines
    known = next((p for p in pipelines if p["id"] == pipeline), None)
    if not known:
        raise ValueError(f"No pipeline {pipeline[:64]!r}; see list_pipelines")
    kinds = {p["name"]: p["kind"] for p in known["params"]}
    roots = [p.resolve() for p in (project.folder, project.library, project.source_assets) if p]
    for name, value in params.items():
        if value in (None, ""):
            continue
        if name in AGENT_REFUSED:
            raise ValueError(f"{name} can only be set by the person, on the asset's page")
        if kinds.get(name) == "file":
            path = Path(str(value)).expanduser()
            if not path.is_absolute() and project.folder:
                path = project.folder / path
            path = path.resolve()
            if not any(path.is_relative_to(root) for root in roots):
                raise ValueError(f"{name} must be a file inside the project")
            params = params | {name: str(path)}
    return start_run(runs, project, asset_id, pipeline, params, asked_by=by)


def resume(runs: RunStore, project: Workspace, asset_id: str, version: str) -> dict:
    args = [
        "asset",
        "resume",
        check(ASSET_ID, asset_id, "asset id"),
        check(VERSION, version, "version"),
        *files_under(project),  # read only when the version is a workflow's
    ]
    return runs.start(project, args, ["asset", "resume"])


def files_under(project: Workspace) -> list[str]:
    """Where a workflow run from the web may import files from: the project, nowhere else."""
    roots = [project.folder] if project.folder else [project.library, project.source_assets]
    return [f"--files-under={root}" for root in roots]


def version_workflow(project: Workspace, asset_id: str, version: str) -> dict:
    """The graph a version was made from, ready to change and run again."""
    asset_id, version = check(ASSET_ID, asset_id, "asset id"), check(VERSION, version, "version")
    return run_json(project, "asset", "workflow", asset_id, version)["workflow"]


def forget(project: Workspace, asset_id: str, stage: str) -> None:
    asset_id, stage = check(ASSET_ID, asset_id, "asset id"), check(STAGE, stage, "stage")
    run_text(project, "asset", "forget", asset_id, stage)


def decide(
    project: Workspace, asset_id: str, version: str, stage: str, approve: bool, note: str
) -> dict:
    return run_json(
        project,
        "asset",
        "approve",
        check(ASSET_ID, asset_id, "asset id"),
        check(VERSION, version, "version"),
        check(STAGE, stage, "stage"),
        "--approve" if approve else "--reject",
        f"--note={note}",
    )


def continue_after_gates(
    runs: RunStore, project: Workspace, asset_id: str, version: str
) -> dict | None:
    """Resume a paused version once nothing on it waits for a person."""
    record = show(project, asset_id, version)
    waiting = any(a.get("state") == "pending" for a in record.get("approvals", []))
    if record.get("status") != "awaiting-approval" or waiting:
        return None
    return resume(runs, project, asset_id, version)


def start_command(
    runs: RunStore, project: Workspace, path: list[str], values: dict[str, str | bool]
) -> dict:
    command = commands.find(commands.tree(project), path)
    return runs.start(project, commands.build_args(command, values), command["path"])
