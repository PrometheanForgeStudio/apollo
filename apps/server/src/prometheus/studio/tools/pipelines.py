"""Pipelines, pipeline commands and their runs."""

from typing import Any

from pydantic_ai import ModelRetry, RunContext

from hephaestus_server import commands
from hephaestus_server.process import PipelineError, run_json
from hephaestus_server.run_log import tail
from hephaestus_server.runs import RunStore
from muse_server import assets
from muse_server.agent_context import active_project, audit_call
from prometheus.studio import agent_commands
from prometheus.studio.tools.common import refused
from prometheus.tooling import ToolContext


def list_pipelines(ctx: RunContext[ToolContext]) -> list:
    """Every asset pipeline and the parameters it takes."""
    return run_json(active_project(ctx), "pipeline", "list")


def plan_pipeline(ctx: RunContext[ToolContext], pipeline: str, params: dict[str, Any]) -> dict:
    """Which provider would do each stage and whether this machine can run it. Runs nothing.
    `past_minutes` is how long it took here before, once it has finished three times.

    Args:
        pipeline: From list_pipelines.
        params: Parameter values by name.
    """
    project = active_project(ctx)
    past = assets.past_minutes(project, pipeline)
    return assets.plan(project, pipeline, params) | {"past_minutes": past}


def list_providers(ctx: RunContext[ToolContext]) -> list:
    """The tools and models Apollo can use, whether they run here, and their licences."""
    providers = run_json(active_project(ctx), "provider", "list")["providers"]
    keys = ("id", "name", "assessment", "licences", "remote")
    return [{k: p[k] for k in keys} for p in providers]


def _no_scripts(pipeline: str) -> None:
    if pipeline in ("change-3d", "create-3d"):
        raise ModelRetry(
            "Agents make and change models with run_build_script, then import the result with "
            "import_project_model (see read_skill apollo-assets)."
        )


def run_pipeline(
    ctx: RunContext[ToolContext], asset_id: str, pipeline: str, params: dict[str, Any]
) -> dict:
    """Run a pipeline as a new version of an asset. Heavy work queues. Never uses remote services.

    Args:
        asset_id: From list_assets or create_asset.
        pipeline: From list_pipelines.
        params: Parameter values by name.
    """
    _no_scripts(pipeline)
    runs = RunStore(ctx.deps.data_dir)
    run = assets.start_run(runs, active_project(ctx), asset_id, pipeline, params)
    audit_call(ctx, "studio.asset.run", asset_id)
    return {"run_id": run["id"], "status": run["status"]}


def propose_run(
    ctx: RunContext[ToolContext], asset_id: str, pipeline: str, params: dict[str, Any]
) -> dict:
    """Ask to run a pipeline as a new version of an asset, for example rigging or animating a
    character. A person approves it on the asset's page before anything runs: you cannot approve
    it. Files it names must be inside the project. Never uses remote services.

    Concept art is drawn here too, on this machine: run prop-3d-from-brief with a `brief`.

    Args:
        asset_id: From list_assets or create_asset.
        pipeline: From list_pipelines.
        params: Parameter values by name.
    """
    _no_scripts(pipeline)
    try:
        run = assets.ask_run(
            RunStore(ctx.deps.data_dir), active_project(ctx), asset_id, pipeline, params, "an agent"
        )
    except (ValueError, PipelineError) as exc:
        raise refused(exc) from None
    audit_call(ctx, "studio.asset.run", asset_id)
    return {"run_id": run["id"], "next": "A person approves it on the asset's page."}


def list_runs(ctx: RunContext[ToolContext], limit: int = 20) -> list:
    """The newest pipeline runs and their status.

    Args:
        limit: How many, at most 100.
    """
    keys = ("id", "title", "status", "created_at", "ended_at", "exit_code")
    runs = RunStore(ctx.deps.data_dir).all()[: max(1, min(limit, 100))]
    # A change's title would carry its whole script.
    return [
        {k: r[k] for k in keys} | {"title": r["title"].split("--param=")[0][:200]} for r in runs
    ]


def read_run_log(ctx: RunContext[ToolContext], run_id: str) -> str:
    """The end of one run's log.

    Args:
        run_id: From list_runs.
    """
    return tail(RunStore(ctx.deps.data_dir).log_path(run_id), 12_000)


def read_script_log(ctx: RunContext[ToolContext], asset_id: str, version: str) -> str:
    """What a version's Blender script printed, or why it failed. Empty until a person has
    approved it and it has run.

    Args:
        asset_id: From list_assets.
        version: Like v0001.
    """
    try:
        record = assets.show(active_project(ctx), asset_id, version)
    except (ValueError, PipelineError) as exc:
        raise refused(exc) from None
    log = record.get("stages", {}).get("change", {}).get("log")
    path = assets.version_file(active_project(ctx), asset_id, version, log) if log else None
    return tail(path, 12_000) if path else "The script has not run."


def list_commands(ctx: RunContext[ToolContext], name: str = "") -> Any:
    """The pipeline commands run_command can run. Without a name, every command and what it
    does; with one, the values it takes.

    Args:
        name: A command from this list, like "polyhaven search".
    """
    found = agent_commands.for_agents(commands.tree(active_project(ctx)))
    if not name:
        return [{"name": n, "help": c.get("help") or ""} for n, c in found.items()]
    command = _command(found, name)
    keys = ("dest", "help", "kind", "required", "default", "choices")
    return {
        "name": name,
        "help": command.get("help") or "",
        "values": [{k: o.get(k) for k in keys} for o in command["options"]],
    }


def _command(found: dict[str, dict], name: str) -> dict:
    if name in agent_commands.NOT_FOR_AGENTS:
        raise ModelRetry(agent_commands.NOT_FOR_AGENTS[name])
    if name not in found:
        raise ModelRetry("No such command. See list_commands.")
    return found[name]


def run_command(
    ctx: RunContext[ToolContext], command: str, values: dict[str, str | bool] | None = None
) -> dict:
    """Run a pipeline command from list_commands. It shows under Runs: check its status with
    list_runs and read what it printed with read_run_log. Never uses remote services.

    Args:
        command: Its name, like "polyhaven search".
        values: Values by `dest`, from list_commands with this command's name.
    """
    project = active_project(ctx)
    found = _command(agent_commands.for_agents(commands.tree(project)), command)
    values = values or {}
    unknown = set(values) - {o["dest"] for o in found["options"]}
    if unknown:
        raise ModelRetry(f"{command} takes no {', '.join(sorted(unknown))}")
    try:
        runs = RunStore(ctx.deps.data_dir)
        run = assets.start_command(runs, project, found["path"], values)
    except (ValueError, PipelineError) as exc:
        raise refused(exc) from None
    audit_call(ctx, "studio.command.run", run["title"][:200])
    return {"run_id": run["id"], "status": run["status"]}
