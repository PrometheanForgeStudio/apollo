"""What a plugin's server code builds with. Import from here, not from the app's internals.

    from prometheus.plugin_api import AdminUser, ServerPlugin

    def register(plugin: ServerPlugin) -> None:
        @plugin.router.get("/hello")
        def hello() -> str:
            return "hello"

It can also give the assistant tools (`plugin.tool`) and react to what happens in the app
(`plugin.on`). Every route needs a signed-in person, and every write their CSRF token. Ask for
more with `AdminUser`. A change that breaks plugins raises `prometheus.plugins.SDK`.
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
from prometheus.tooling import ToolContext

__all__ = [
    "AdminUser",
    "Authed",
    "CurrentUser",
    "DbSession",
    "Event",
    "RunContext",
    "ServerPlugin",
    "SettingsStore",
    "ToolContext",
]


@dataclass
class ServerPlugin:
    """What `register` is given."""

    name: str
    data_dir: Path
    """The plugin's own folder for what it saves. It stays when the plugin is removed."""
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

    def on(self, pattern: str) -> Callable[[Callable[[Event], None]], Callable[[Event], None]]:
        """Calls the function for each event whose name matches, such as "user.*". It runs
        on the plugin's own thread, after the fact."""

        def add(function: Callable[[Event], None]) -> Callable[[Event], None]:
            self.listeners.append((pattern, function))
            return function

        return add
