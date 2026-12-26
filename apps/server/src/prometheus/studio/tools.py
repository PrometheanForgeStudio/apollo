"""What the assistant, and agents over MCP, can do with the studio.

Tools that only read are also offered over MCP, so Claude Code, omp and other agents see the
library, plans and runs. Tools that change something ask an admin in the chat first.
"""

from typing import Any

from pydantic_ai import RunContext, Tool
from sqlmodel import Session

from prometheus import audit
from prometheus.studio import assets
from prometheus.studio.pipeline import run_json
from prometheus.studio.projects import ProjectStore
from prometheus.studio.runs import RunStore, tail
from prometheus.tooling import ToolContext


def _project(ctx: RunContext[ToolContext]):
    return ProjectStore(ctx.deps.data_dir).active()


def _record(ctx: RunContext[ToolContext], action: str, target: str) -> None:
    with Session(ctx.deps.engine) as db:
        audit.record(db, ctx.deps.username, f"{action}.assistant", target)


def studio_project(ctx: RunContext[ToolContext]) -> dict:
    """The project opened last: its folder, asset library and source-assets folder."""
    p = _project(ctx)
    return {
        "name": p.name,
        "title": p.title,
        "folder": str(p.folder) if p.folder else None,
        "repo_root": str(p.repo_root) if p.repo_root else None,
        "library": str(p.library),
        "source_assets": str(p.source_assets),
    }


def list_assets(ctx: RunContext[ToolContext]) -> dict:
    """Every asset in the library with its latest version, level and licence."""
    return assets.list_assets(_project(ctx))


def show_asset(ctx: RunContext[ToolContext], asset_id: str, version: str | None = None) -> dict:
    """One asset, or one version's full manifest (stages, artifacts, validation, licence).

    Args:
        asset_id: From list_assets.
        version: Like v0001. Leave out for the asset's overview.
    """
    return assets.show(_project(ctx), asset_id, version)


def list_pipelines(ctx: RunContext[ToolContext]) -> list:
    """Every asset pipeline and the parameters it takes."""
    return run_json(_project(ctx), "pipeline", "list")


def plan_pipeline(ctx: RunContext[ToolContext], pipeline: str, params: dict[str, Any]) -> dict:
    """Which provider would do each stage and whether this machine can run it. Runs nothing.

    Args:
        pipeline: From list_pipelines.
        params: Parameter values by name.
    """
    return assets.plan(_project(ctx), pipeline, params)


def list_providers(ctx: RunContext[ToolContext]) -> list:
    """The tools and models Apollo can use, whether they run here, and their licences."""
    providers = run_json(_project(ctx), "provider", "list")["providers"]
    keys = ("id", "name", "assessment", "licences", "remote")
    return [{k: p[k] for k in keys} for p in providers]


def list_runs(ctx: RunContext[ToolContext], limit: int = 20) -> list:
    """The newest pipeline runs and their status.

    Args:
        limit: How many, at most 100.
    """
    keys = ("id", "title", "status", "created_at", "ended_at", "exit_code")
    runs = RunStore(ctx.deps.data_dir).all()[: max(1, min(limit, 100))]
    return [{k: r[k] for k in keys} for r in runs]


def read_run_log(ctx: RunContext[ToolContext], run_id: str) -> str:
    """The end of one run's log.

    Args:
        run_id: From list_runs.
    """
    return tail(RunStore(ctx.deps.data_dir).log_path(run_id), 12_000)


def create_asset(
    ctx: RunContext[ToolContext],
    name: str,
    category: str = "prop",
    engine: str = "godot",
    brief: str = "",
) -> dict:
    """Create an empty asset in the library.

    Args:
        name: Shown to people.
        category: prop, environment, character, sprite, texture, ui, audio, music, vfx or other.
        engine: godot, unreal, unity or generic.
        brief: What it is and where it is used.
    """
    record = assets.create(_project(ctx), name, category, engine, brief)
    _record(ctx, "studio.asset.create", record["id"])
    return record


def run_pipeline(
    ctx: RunContext[ToolContext], asset_id: str, pipeline: str, params: dict[str, Any]
) -> dict:
    """Run a pipeline as a new version of an asset. Heavy work queues. Never uses remote services.

    Args:
        asset_id: From list_assets or create_asset.
        pipeline: From list_pipelines.
        params: Parameter values by name.
    """
    runs = RunStore(ctx.deps.data_dir)
    run = assets.start_run(runs, _project(ctx), asset_id, pipeline, params)
    _record(ctx, "studio.asset.run", asset_id)
    return {"run_id": run["id"], "status": run["status"]}


def publish_asset(ctx: RunContext[ToolContext], asset_id: str, version: str) -> dict:
    """Put a packaged version into the game folder, replacing what was published before.

    Args:
        asset_id: From list_assets.
        version: A version show_asset says is exported.
    """
    args = [
        assets.check(assets.ASSET_ID, asset_id, "asset id"),
        f"--version={assets.check(assets.VERSION, version, 'version')}",
    ]
    out = run_json(_project(ctx), "asset", "publish", *args)
    _record(ctx, "studio.asset.publish", asset_id)
    return out


TOOLS = (
    Tool(studio_project),
    Tool(list_assets),
    Tool(show_asset),
    Tool(list_pipelines),
    Tool(plan_pipeline),
    Tool(list_providers),
    Tool(list_runs),
    Tool(read_run_log),
    Tool(create_asset, requires_approval=True),
    Tool(run_pipeline, requires_approval=True),
    Tool(publish_asset, requires_approval=True),
)
