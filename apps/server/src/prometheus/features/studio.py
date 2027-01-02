"""The asset studio: library, pipelines, reviews, runs, providers, files.

The assistant has deliberately no tool to approve a gate: in the chat, those decisions are
a person's. An MCP token with full control can decide one (see prometheus.mcp_api).
"""

import asyncio
import contextlib
import logging
import os
from collections.abc import AsyncIterator
from pathlib import Path

from fastapi import FastAPI

# The engine and muse are plugins, loaded before this; without them, the pinned checkouts.
from prometheus import plugin_checkouts  # noqa: F401

# isort: split
from hephaestus_server.runs import RunStore
from muse_server import agent_nodes, autopilot, task_list, team
from muse_server.projects import ProjectStore
from prometheus import workspace
from prometheus.assistant import skill_jobs
from prometheus.features import Feature
from prometheus.studio import api, blender_mcp, builds, pixel_engine, play
from prometheus.studio.engine_host import watch_runs
from prometheus.studio.tools import TOOLS, skills_root
from prometheus.tooling import LocalMcp, Specialist

log = logging.getLogger(__name__)


async def _schedule(runs: RunStore) -> None:
    while True:
        try:
            await asyncio.to_thread(runs.tick)
        except Exception:
            log.exception("couldn't advance the run queue")
        await asyncio.sleep(2)


def _find_installed_agents() -> None:
    """Let the chat start the agent program Apollo installed (`tools.core.claude_acp_setup`).
    Last on the path, so one the person installed themselves still wins."""
    override = os.environ.get("APOLLO_CLAUDE_ACP_DIR")
    root = Path(override or "~/apollo/engines/claude-agent-acp").expanduser()
    found = str(root / "node_modules" / ".bin")
    path = os.environ.get("PATH", os.defpath)
    if found not in path.split(os.pathsep):
        os.environ["PATH"] = f"{path}{os.pathsep}{found}"


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    data_dir = app.state.settings.data_dir
    _find_installed_agents()
    # The engine's processes read plugins' nodes, models and workflows from here.
    plugin_dir, before = "APOLLO_PLUGIN_DIR", os.environ.get("APOLLO_PLUGIN_DIR")
    os.environ[plugin_dir] = before or str(data_dir / "plugins")
    watch_runs(data_dir, app.state.db.engine)
    blender_mcp.watch(data_dir, app.state.db.engine)

    def game_repo() -> Path | None:
        repo = ProjectStore(data_dir).active().repo_root
        return repo if repo and repo.is_dir() else None

    # External agents (Claude Code, omp, ...) work in the game repository.
    workspace.set_agent_root(data_dir, game_repo)
    # A task's chat works on the task's own branch.
    workspace.set_chat_root(data_dir, lambda chat: builds.chat_root(data_dir, chat))
    # Which skill does a job can differ by project.
    skill_jobs.set_scopes(
        data_dir,
        lambda: {p.name: p.title for p in ProjectStore(data_dir).all()[1]},
        lambda: ProjectStore(data_dir).active().name,
    )
    ticking = asyncio.create_task(_schedule(RunStore(data_dir)))
    working = asyncio.create_task(autopilot.run(app))
    answering = asyncio.create_task(agent_nodes.AgentNodes(app).run())
    yield
    play.stop(data_dir)
    for task in (ticking, working, answering):
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task
    workspace.set_agent_root(data_dir, None)
    workspace.set_chat_root(data_dir, None)
    skill_jobs.set_scopes(data_dir, None)
    watch_runs(data_dir, None)
    blender_mcp.watch(data_dir, None)
    if before is None:
        os.environ.pop(plugin_dir, None)


def _specialists(data_dir: Path) -> list[Specialist]:
    project = ProjectStore(data_dir).active()
    return [
        Specialist(r.name, r.description, team.briefing(r), r.tools)
        for r in team.roles(project).values()
        if not r.lead
    ]


def _local_mcp(data_dir: Path) -> list[LocalMcp]:
    return [*blender_mcp.local_mcp(data_dir), *pixel_engine.local_mcp(data_dir)]


def _briefing(data_dir: Path, conversation_id: str) -> str:
    """A task's chat works as the task's role, and a review chat as the reviewer."""
    project = ProjectStore(data_dir).active()
    build = builds.of_chat(data_dir, conversation_id)
    if not build or build["project"] != project.name:
        return ""
    found = team.roles(project)
    reviews = (c for k, c in build["conversations"].items() if k.startswith("review:"))
    if conversation_id in reviews and "reviewer" in found:
        return team.briefing(found["reviewer"])
    try:
        task = next((t for t in task_list.tasks(project) if t.get("id") == build["task_id"]), {})
    except ValueError:
        return ""
    role = found.get(task.get("role") or "")
    return team.briefing(role) if role else ""


feature = Feature(
    routers=(api.router,),
    tools=TOOLS,
    lifespan=lifespan,
    skills=skills_root,
    local_mcp=_local_mcp,
    specialists=_specialists,
    briefing=_briefing,
)
