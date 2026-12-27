"""FastAPI application: the Prometheus API under /api."""

from __future__ import annotations

import contextlib
import logging
from collections.abc import AsyncIterator, Sequence

from fastapi import FastAPI
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session
from starlette.routing import Route

from prometheus import __version__, features
from prometheus.ai_secrets import encrypt_plaintext_secrets
from prometheus.api import audit, auth, jobs, system, users
from prometheus.api.settings import router as settings_router
from prometheus.assistant.external import Asks
from prometheus.assistant.turns import Turns
from prometheus.auth.deps import require_admin, require_user
from prometheus.auth.service import LoginThrottle
from prometheus.config import Settings as SettingsConfig
from prometheus.core_tools import TOOLS as CORE_TOOLS
from prometheus.core_tools import search_tool
from prometheus.crypto import SecretBox
from prometheus.db import create_database
from prometheus.identity import APP
from prometheus.jobs import JobManager
from prometheus.security_headers import JsonBodyLimitMiddleware, SecurityHeadersMiddleware

log = logging.getLogger(__name__)


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.login_throttle = LoginThrottle()
    app.state.jobs = JobManager()
    app.state.turns = Turns()
    async with contextlib.AsyncExitStack() as stack:
        for feature in app.state.features:
            if feature.lifespan:
                await stack.enter_async_context(feature.lifespan(app))
        yield
    await app.state.turns.shutdown()
    await app.state.jobs.shutdown()


def create_app(
    settings: SettingsConfig | None = None, enabled: Sequence[str] | None = None
) -> FastAPI:
    """`enabled` overrides the features app.json turns on."""
    config = settings or SettingsConfig()

    app = FastAPI(
        title=APP.name,
        version=__version__,
        lifespan=lifespan,
        # Served below, to admins only.
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    db = create_database(config)
    db.migrate()

    app.state.settings = config
    app.state.db = db
    app.state.secret_box = SecretBox(config.data_dir)
    with Session(db.engine) as session:
        encrypt_plaintext_secrets(session, app.state.secret_box)

    # Public: setup, login, status, logout.
    app.include_router(auth.router, prefix="/api")
    # Requires a signed-in session.
    app.include_router(settings_router, prefix="/api", dependencies=[require_user])
    app.include_router(system.router, prefix="/api", dependencies=[require_user])
    app.include_router(users.router, prefix="/api", dependencies=[require_user])
    app.include_router(audit.router, prefix="/api", dependencies=[require_user])
    app.include_router(jobs.router, prefix="/api", dependencies=[require_user])
    loaded = features.load(APP.features if enabled is None else enabled)
    app.state.tools = [*CORE_TOOLS, *(tool for feature in loaded for tool in feature.tools)]
    app.state.tools.append(search_tool(tuple(app.state.tools)))
    app.state.features = loaded
    app.state.actions = {a.id: a for feature in loaded for a in feature.actions}
    app.state.agents = {a.id: a for feature in loaded for a in feature.agents}
    app.state.asks = Asks()
    for feature in loaded:
        for router in feature.public_routers:
            app.include_router(router, prefix="/api")
        for path, endpoint in feature.endpoints:
            app.router.routes.append(Route(path, endpoint=endpoint))
        for router in feature.routers:
            app.include_router(router, prefix="/api", dependencies=[require_user])

    @app.get("/api/openapi.json", include_in_schema=False, dependencies=[require_admin])
    def openapi_schema() -> JSONResponse:
        return JSONResponse(app.openapi())

    @app.get("/api/docs", include_in_schema=False, dependencies=[require_admin])
    def api_docs() -> HTMLResponse:
        return get_swagger_ui_html(openapi_url="/api/openapi.json", title=f"{APP.name} API")

    app.add_middleware(JsonBodyLimitMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)

    # Mounted last so /api routes win. In development `next dev` serves the UI instead.
    if (config.web_dir / "index.html").is_file():
        app.mount("/", StaticFiles(directory=config.web_dir, html=True), name="web")

    return app
