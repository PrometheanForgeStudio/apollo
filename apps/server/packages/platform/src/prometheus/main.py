"""FastAPI application: the Prometheus API under /api."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
from collections.abc import AsyncIterator, Sequence
from pathlib import Path

from fastapi import FastAPI
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse, JSONResponse
from sqlmodel import Session
from starlette.routing import Route

from prometheus import __version__, catalog, features
from prometheus import audit as audit_log
from prometheus import plugins as plugin_store
from prometheus.api import audit, auth, jobs, plugins, system, users
from prometheus.api import catalog as catalog_api
from prometheus.api.settings import router as settings_router
from prometheus.auth.deps import require_admin, require_user
from prometheus.auth.service import LoginThrottle
from prometheus.config import Settings as SettingsConfig
from prometheus.crypto import SecretBox
from prometheus.db import create_database
from prometheus.identity import APP
from prometheus.jobs import JobManager
from prometheus.plugin_host import PluginHost
from prometheus.security_headers import JsonBodyLimitMiddleware, SecurityHeadersMiddleware
from prometheus.web_files import WebFiles

log = logging.getLogger(__name__)


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.login_throttle = LoginThrottle()
    host: PluginHost = app.state.plugin_host
    app.state.jobs = JobManager(finished=host.job_finished)
    async with contextlib.AsyncExitStack() as stack:
        for feature in [*app.state.parts, *app.state.features]:
            if feature.lifespan:
                try:
                    await stack.enter_async_context(feature.lifespan(app))
                except Exception as exc:
                    if not host.failed(feature, exc):
                        raise  # the app's own: it does not start without it
        # Running from the start: a plugin may offer a tool or listen for an event.
        await asyncio.to_thread(host.start)
        updating = (
            asyncio.create_task(_keep_updated(app)) if app.state.settings.catalog_updates else None
        )
        yield
        if updating:
            updating.cancel()
    await app.state.jobs.shutdown()
    host.close()


UPDATE_AFTER = 60
UPDATE_EVERY = 24 * 60 * 60


async def _keep_updated(app: FastAPI) -> None:
    """Installed catalog items are updated soon after the app starts, then daily."""
    await asyncio.sleep(UPDATE_AFTER)
    while True:
        try:
            done = await asyncio.to_thread(catalog.update_all, app.state.settings.data_dir)
            with Session(app.state.db.engine) as db:
                for kind, name, outcome in done:
                    if outcome in ("updated", "held"):
                        audit_log.record(db, "system", f"catalog.{outcome}", f"{kind}/{name}")
        except Exception:
            log.exception("couldn't update the catalogs")
        await asyncio.sleep(UPDATE_EVERY)


def _plugins(config: SettingsConfig, host: PluginHost) -> tuple[list[features.Feature], list[str]]:
    """Puts in what the app ships with and what is being written, then loads the plugins that
    are parts of the app. Also says what went wrong."""
    failed = []
    if config.bundled_plugins:
        failed = plugin_store.bundled(config.data_dir, APP.plugins)
    for source in filter(None, config.dev_plugins.split(os.pathsep)):
        plugin_store.link(config.data_dir, Path(source))
    loaded = host.load_at_start()
    return loaded, [*failed, *host.errors()]


@contextlib.contextmanager
def _needing(problems: list[str]):
    """An app may be built on a plugin. Without it, say that rather than which import failed."""
    try:
        yield
    except ImportError as exc:
        if not problems:
            raise
        raise RuntimeError(
            f"{APP.name} needs a plugin that is not there: {'; '.join(problems)}. "
            "Plugins it ships with are fetched as it starts: check the network and start again."
        ) from exc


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

    # Public: setup, login, status, logout.
    app.include_router(auth.router, prefix="/api")
    # Requires a signed-in session.
    app.include_router(settings_router, prefix="/api", dependencies=[require_user])
    app.include_router(system.router, prefix="/api", dependencies=[require_user])
    app.include_router(users.router, prefix="/api", dependencies=[require_user])
    app.include_router(audit.router, prefix="/api", dependencies=[require_user])
    app.include_router(jobs.router, prefix="/api", dependencies=[require_user])
    app.include_router(plugins.router, prefix="/api", dependencies=[require_user])
    app.include_router(catalog_api.router, prefix="/api", dependencies=[require_user])
    # After the app's routes there: the rest of /api/plugins/<name>/ is the plugin's.
    app.state.plugin_host = PluginHost(app)
    app.mount("/api/plugins", app.state.plugin_host)
    host: PluginHost = app.state.plugin_host
    plugin_features, problems = _plugins(config, host)
    ids = APP.features if enabled is None else enabled
    with _needing(problems):
        loaded = [*features.load(ids), *plugin_features]
    app.state.features = loaded
    app.state.actions = {a.id: a for feature in loaded for a in feature.actions}
    app.state.agents = {a.id: a for feature in loaded for a in feature.agents}
    with _needing(problems):
        app.state.parts = features.parts()
    for part in app.state.parts:
        if part.setup:
            part.setup(app, ids)
    for feature in plugin_features:
        if feature.setup:
            try:
                feature.setup(app, ids)
            except Exception as exc:
                host.failed(feature, exc)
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
        web = WebFiles(config.data_dir, directory=config.web_dir, html=True)
        app.mount("/", web, name="web")

    return app
