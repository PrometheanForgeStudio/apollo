"""The asset studio: library, pipelines, reviews, runs, providers, files.

There is deliberately no tool to approve a gate: those decisions are a person's.
"""

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from pathlib import Path

from fastapi import FastAPI

from prometheus import workspace
from prometheus.features import Feature
from prometheus.studio import api
from prometheus.studio.projects import ProjectStore
from prometheus.studio.runs import RunStore
from prometheus.studio.tools import TOOLS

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
    ticking = asyncio.create_task(_schedule(RunStore(data_dir)))
    yield
    ticking.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await ticking
    workspace.set_agent_root(data_dir, None)


feature = Feature(routers=(api.router,), tools=TOOLS, lifespan=lifespan)
