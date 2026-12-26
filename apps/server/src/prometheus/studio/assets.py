"""Asset library operations, shared by the API and the assistant's tools."""

import re
from pathlib import Path
from typing import Any

from prometheus.studio import commands
from prometheus.studio.pipeline import PipelineError, run_json
from prometheus.studio.projects import Project
from prometheus.studio.runs import RunStore

ASSET_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
VERSION = re.compile(r"^v\d{4,}$")
STAGE = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,63}$")
PIPELINE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
PARAM = re.compile(r"^[a-z][a-z0-9_.]{0,63}$")
PARAM_LIMIT = 20_000


def check(pattern: re.Pattern[str], value: str, what: str) -> str:
    # Also keeps a value from being read as an option: none of these may start with "-".
    if not pattern.fullmatch(value):
        raise ValueError(f"Bad {what}: {value[:80]!r}")
    return value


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


def list_assets(project: Project) -> dict:
    return run_json(project, "asset", "list")


def show(project: Project, asset_id: str, version: str | None = None) -> dict:
    args = ["asset", "show", check(ASSET_ID, asset_id, "asset id")]
    if version:
        args.append(f"--version={check(VERSION, version, 'version')}")
    return run_json(project, *args)


def create(project: Project, name: str, category: str, engine: str, brief: str) -> dict:
    if name.startswith("-"):
        raise ValueError("A name can't start with a dash")
    options = [f"--category={category}", f"--engine={engine}", f"--brief={brief}"]
    return run_json(project, "asset", "new", name, *options)


NOTE = re.compile(r"^n\d{1,6}$")
CHANGE_STAGE = "change"
"""The stage that runs an agent's Blender script. Only a person approves it (ADR 0008)."""


def notes(project: Project, asset_id: str) -> list:
    return run_json(project, "asset", "note", "list", check(ASSET_ID, asset_id, "asset id"))


def add_note(
    project: Project, asset_id: str, version: str, text: str, point: list[float] | None, by: str
) -> dict:
    args = [
        check(ASSET_ID, asset_id, "asset id"),
        f"--version={check(VERSION, version, 'version')}",
        f"--text={text}",
        f"--by={by}",
    ]
    if point:
        args.append("--point=" + ",".join(str(float(v)) for v in point))
    return run_json(project, "asset", "note", "add", *args)


def reply_note(project: Project, asset_id: str, note_id: str, text: str, by: str) -> dict:
    ids = [check(ASSET_ID, asset_id, "asset id"), check(NOTE, note_id, "note id")]
    return run_json(project, "asset", "note", "reply", *ids, f"--text={text}", f"--by={by}")


def set_note(project: Project, asset_id: str, note_id: str, status: str) -> dict:
    ids = [check(ASSET_ID, asset_id, "asset id"), check(NOTE, note_id, "note id")]
    if status not in ("open", "done", "declined"):
        raise ValueError("status is open, done or declined")
    return run_json(project, "asset", "note", "set", *ids, status)


def change(
    runs: RunStore,
    project: Project,
    asset_id: str,
    version: str,
    script: str,
    note_ids: list[str],
) -> dict:
    """Queue a change as a new version. It stops for a person before the script runs."""
    params: dict[str, Any] = {
        "change_version": check(VERSION, version, "version"),
        "script": script,
        "notes": ",".join(check(NOTE, n, "note id") for n in note_ids),
    }
    params["engine"] = show(project, asset_id)["engine"]
    base = show(project, asset_id, version)["params"]
    params |= {k: base.get(k) for k in ("max_triangles", "max_texture_px")}
    return start_run(runs, project, asset_id, "change-3d", params)


def decide(
    project: Project, asset_id: str, version: str, stage: str, approve: bool, note: str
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


def plan(project: Project, pipeline: str, params: dict[str, Any]) -> dict:
    """A plan that can't run comes back as {ok: false, error}, not as an exception."""
    check(PIPELINE, pipeline, "pipeline")
    try:
        return run_json(project, "pipeline", "plan", pipeline, *param_args(params))
    except PipelineError as exc:
        return {"ok": False, "error": str(exc)}


def start_run(
    runs: RunStore,
    project: Project,
    asset_id: str,
    pipeline: str,
    params: dict[str, Any],
    from_version: str | None = None,
    allow_remote: bool = False,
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
    if allow_remote:
        args.append("--allow-remote")
    return runs.start(project, args, ["asset", "run"])


def resume(runs: RunStore, project: Project, asset_id: str, version: str) -> dict:
    args = [
        "asset",
        "resume",
        check(ASSET_ID, asset_id, "asset id"),
        check(VERSION, version, "version"),
    ]
    return runs.start(project, args, ["asset", "resume"])


def continue_after_gates(
    runs: RunStore, project: Project, asset_id: str, version: str
) -> dict | None:
    """Resume a paused version once nothing on it waits for a person."""
    record = show(project, asset_id, version)
    waiting = any(a.get("state") == "pending" for a in record.get("approvals", []))
    if record.get("status") != "awaiting-approval" or waiting:
        return None
    return resume(runs, project, asset_id, version)


def version_file(project: Project, asset_id: str, version: str, relative: str) -> Path | None:
    """A file inside one version's folder, links followed, or None."""
    check(ASSET_ID, asset_id, "asset id")
    check(VERSION, version, "version")
    base = (project.library / asset_id / version).resolve()
    if "\0" in relative:
        return None
    target = (base / relative).resolve()
    return target if target.is_relative_to(base) and target.is_file() else None


def start_command(
    runs: RunStore, project: Project, path: list[str], values: dict[str, str | bool]
) -> dict:
    command = commands.find(commands.tree(project), path)
    return runs.start(project, commands.build_args(command, values), command["path"])
