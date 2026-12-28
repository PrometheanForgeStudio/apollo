"""The asset studio: library, pipelines, reviews, runs, providers, files.

The assistant has deliberately no tool to approve a gate: in the chat, those decisions are
a person's. An MCP token with full control can decide one (see prometheus.mcp_api).
"""

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from pathlib import Path

from fastapi import FastAPI

from prometheus import workspace
from prometheus.features import Feature
from prometheus.studio import api, builds, overview, play, team
from prometheus.studio.projects import ProjectStore
from prometheus.studio.runs import RunStore
from prometheus.studio.tools import TOOLS, skills_root
from prometheus.tooling import Specialist

log = logging.getLogger(__name__)


async def _schedule(runs: RunStore) -> None:
    while True:
        try:
            await asyncio.to_thread(runs.tick)
        except Exception:
            log.exception("couldn't advance the run queue")
        await asyncio.sleep(2)


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    data_dir = app.state.settings.data_dir

    def game_repo() -> Path | None:
        repo = ProjectStore(data_dir).active().repo_root
        return repo if repo and repo.is_dir() else None

    # External agents (Claude Code, omp, ...) work in the game repository.
    workspace.set_agent_root(data_dir, game_repo)
    # A task's chat works on the task's own branch.
    workspace.set_chat_root(data_dir, lambda chat: builds.chat_root(data_dir, chat))
    ticking = asyncio.create_task(_schedule(RunStore(data_dir)))
    yield
    play.stop(data_dir)
    ticking.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await ticking
    workspace.set_agent_root(data_dir, None)
    workspace.set_chat_root(data_dir, None)


def _specialists(data_dir: Path) -> list[Specialist]:
    project = ProjectStore(data_dir).active()
    return [
        Specialist(r.name, r.description, team.briefing(r), r.tools)
        for r in team.roles(project).values()
        if not r.lead
    ]


def _briefing(data_dir: Path, conversation_id: str) -> str:
    """A task's chat works as the task's role."""
    project = ProjectStore(data_dir).active()
    build = builds.of_chat(data_dir, conversation_id)
    if not build or build["project"] != project.name:
        return ""
    try:
        task = next((t for t in overview.tasks(project) if t.get("id") == build["task_id"]), {})
    except ValueError:
        return ""
    role = team.roles(project).get(task.get("role") or "")
    return team.briefing(role) if role else ""


feature = Feature(
    routers=(api.router,),
    tools=TOOLS,
    lifespan=lifespan,
    skills=skills_root,
    specialists=_specialists,
    briefing=_briefing,
)
