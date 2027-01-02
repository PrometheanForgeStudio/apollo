"""What the assistant's package sets up whether or not the chat is on: other features, such as
the app as an MCP server, use the same tools."""

import contextlib
from collections.abc import AsyncIterator, Sequence

from fastapi import FastAPI
from sqlmodel import Session

from prometheus import catalog
from prometheus.ai_secrets import encrypt_plaintext_secrets
from prometheus.assistant import catalog_plugins, catalog_review, catalog_skills
from prometheus.assistant.external import Asks
from prometheus.assistant.interface import ui_tools
from prometheus.assistant.skills import skill_tools
from prometheus.assistant.turns import Turns
from prometheus.core_tools import TOOLS as CORE_TOOLS
from prometheus.core_tools import search_tool
from prometheus.features import Feature


def setup(app: FastAPI, ids: Sequence[str]) -> None:
    with Session(app.state.db.engine) as session:
        encrypt_plaintext_secrets(session, app.state.secret_box)
    loaded = app.state.features
    defaults = []
    if "assistant" in ids:
        roots = [f.skills() for f in loaded if f.skills]
        defaults = [*skill_tools(roots), *ui_tools()]
    offered = [*CORE_TOOLS, *defaults, *(tool for feature in loaded for tool in feature.tools)]
    # A later tool takes the place of an earlier one of its name, so an app can replace one.

    def offer() -> None:
        """The app's tools and the plugins'; again whenever a plugin comes or goes."""
        host = app.state.plugin_host
        tools = list({tool.name: tool for tool in (*offered, *host.tools())}.values())
        app.state.tools = [*map(host.watched, tools), search_tool(tuple(tools))]

    offer()
    app.state.plugin_host.changed.append(offer)
    app.state.asks = Asks()
    catalog.set_review(app.state.settings.data_dir, catalog_review.review(app))


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.turns = Turns()
    yield
    await app.state.turns.shutdown()


catalog.register(catalog_skills.KIND)
catalog.register(catalog_plugins.MCP)
catalog.register(catalog_plugins.PLUGINS)
part = Feature(setup=setup, lifespan=lifespan)
