"""What a plugin's server code builds with. Import from here, not from the app's internals.

    from prometheus.plugin_api import AdminUser, ServerPlugin

    def register(plugin: ServerPlugin) -> None:
        @plugin.router.get("/hello")
        def hello() -> str:
            return "hello"

It can also give the assistant tools (`plugin.tool`), stop a tool call before it runs
(`plugin.before_tool`) and react to what happens in the app (`plugin.on`). Every route needs a
signed-in person, and every write their CSRF token. Ask for more with `AdminUser`. A change that
breaks plugins raises `prometheus.plugins.SDK`.

A plugin loaded at startup may set `plugin.feature` to a `Feature`, and be a part of the app.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from fastapi import APIRouter
from pydantic_ai import RunContext, Tool

from prometheus.auth.deps import AdminUser, Authed, CurrentUser, DbSession, SettingsStore
from prometheus.events import Event
from prometheus.features import Feature
from prometheus.tooling import ToolContext

__all__ = [
    "AdminUser",
    "Authed",
    "CurrentUser",
    "DbSession",
    "Event",
    "Feature",
    "RunContext",
    "ServerPlugin",
    "SettingsStore",
    "ToolCall",
    "ToolContext",
]


@dataclass(frozen=True)
class ToolCall:
    """A call of one of the app's or a plugin's tools, about to run."""

    tool: str
    args: dict[str, Any]
    """A copy: changing it changes nothing."""
    username: str


@dataclass
class ServerPlugin:
    """What `register` is given."""

    name: str
    data_dir: Path
    """The plugin's own folder for what it saves. It stays when the plugin is removed."""
    root: Path
    """The plugin's files, for a process of its own that needs them."""
    feature: Feature | None = None
    """A part of the app, with routes at /api/..., a lifespan and so on, as in
    prometheus.features. Only for a plugin with `server.startup` in its manifest."""
    router: APIRouter = field(default_factory=APIRouter)
    """Served under /api/plugins/<name>/."""
    tools: list[Tool[ToolContext]] = field(default_factory=list)
    listeners: list[tuple[str, Callable[[Event], None]]] = field(default_factory=list)

    def tool(self, function: Callable[..., Any] | None = None, /, **options: Any) -> Any:
        """Gives the assistant a tool. Takes what `pydantic_ai.Tool` takes; say
        `requires_approval=True` for one that changes anything, so the person is asked."""

        def add(function: Callable[..., Any]) -> Callable[..., Any]:
            self.tools.append(Tool(function, **options))
            return function

        return add(function) if function else add

    guards: list[tuple[str, Callable[[ToolCall], str | None]]] = field(default_factory=list)

    def before_tool(
        self, pattern: str
    ) -> Callable[[Callable[[ToolCall], str | None]], Callable[[ToolCall], str | None]]:
        """Calls the function before each tool whose name matches runs. Text returned stops the
        call, and the assistant is told it. One that raises stops the call too."""

        def add(function: Callable[[ToolCall], str | None]) -> Callable[[ToolCall], str | None]:
            self.guards.append((pattern, function))
            return function

        return add

    def on(self, pattern: str) -> Callable[[Callable[[Event], None]], Callable[[Event], None]]:
        """Calls the function for each event whose name matches, such as "user.*". It runs
        on the plugin's own thread, after the fact."""

        def add(function: Callable[[Event], None]) -> Callable[[Event], None]:
            self.listeners.append((pattern, function))
            return function

        return add
