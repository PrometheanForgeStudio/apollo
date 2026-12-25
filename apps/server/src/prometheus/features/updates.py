"""Release notices from the repo's GitHub releases."""

import asyncio
import contextlib
from collections.abc import AsyncIterator

from fastapi import FastAPI
from pydantic_ai import RunContext, Tool
from sqlmodel import Session

from prometheus import audit
from prometheus.api import update
from prometheus.automation import Action
from prometheus.features import Feature
from prometheus.jobs import Job
from prometheus.tooling import ToolContext


def get_update_status(ctx: RunContext[ToolContext]) -> dict:
    """The installed version, the latest release, and whether the update check is on."""
    with Session(ctx.deps.engine) as db:
        return update.current_status(db).model_dump()


def set_update_notice(ctx: RunContext[ToolContext], enabled: bool) -> str:
    """Turn the daily check for new releases on or off."""
    with Session(ctx.deps.engine) as db:
        update.save_enabled(db, enabled)
        audit.record(db, ctx.deps.username, "settings.update_notice", "on" if enabled else "off")
    return "Saved."


async def check_for_updates(app: FastAPI, who: ToolContext, prompt: str, job: Job) -> None:
    def check() -> str | None:
        with Session(who.engine) as db:
            update.check_for_update(db)
            return update.current_status(db).latest

    latest = await asyncio.to_thread(check)
    job.log(f"Latest release: {latest or 'none'}")


def check_if_due(app: FastAPI) -> None:
    with Session(app.state.db.engine) as db:
        if update.check_due(db):
            update.check_for_update(db)


async def watch(app: FastAPI) -> None:
    while True:
        # A failed check is already logged, and is tried again in an hour.
        with contextlib.suppress(Exception):
            await asyncio.to_thread(check_if_due, app)
        await asyncio.sleep(60 * 60)


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    watching = asyncio.create_task(watch(app))
    yield
    watching.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await watching


feature = Feature(
    lifespan=lifespan,
    actions=(Action("check_for_updates", check_for_updates),),
    routers=(update.router,),
    tools=(Tool(get_update_status), Tool(set_update_notice, requires_approval=True)),
)
