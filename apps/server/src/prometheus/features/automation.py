"""Schedules and webhooks that run the features' actions."""

import asyncio
import contextlib
import logging
import re
from collections.abc import AsyncIterator

from fastapi import FastAPI

from prometheus.api import automation as api
from prometheus.automation import Runner
from prometheus.features import Feature


class HideWebhookSecret(logging.Filter):
    """A webhook's address is its key: keep it out of the access log."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(
                re.sub(r"(/automation/hooks/)[^/?\s]+", r"\1[hidden]", a)
                if isinstance(a, str)
                else a
                for a in record.args
            )
        return True


hide_secret = HideWebhookSecret()


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Uvicorn has set up its logging by now; adding the same filter again does nothing.
    logging.getLogger("uvicorn.access").addFilter(hide_secret)
    app.state.runner = Runner(app)
    watching = asyncio.create_task(app.state.runner.watch())
    yield
    watching.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await watching


feature = Feature(routers=(api.router,), public_routers=(api.public_router,), lifespan=lifespan)
