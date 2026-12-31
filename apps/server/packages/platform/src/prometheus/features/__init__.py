"""Optional features.

An app turns features on in app.json ("features"). Each one is a module here, named
after its id, with a `feature` object saying what it adds. The web UI has the matching
registry in apps/web/features.
"""

from __future__ import annotations

from pkgutil import extend_path

# Other packages, and the app itself, add modules here.
__path__ = extend_path(__path__, __name__)

from collections.abc import Callable, Sequence
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from importlib import import_module
from importlib.metadata import entry_points
from pathlib import Path
from pkgutil import iter_modules

from fastapi import APIRouter, FastAPI
from pydantic_ai import Tool
from starlette.types import ASGIApp

from prometheus.tooling import Action, LocalMcp, Specialist, ToolContext


@dataclass(frozen=True)
class AgentPreset:
    """An agent the chat can use through the Agent Client Protocol."""

    id: str
    """The provider kind."""
    label: str
    command: str | None
    """How to start it. None: the admin says."""


@dataclass(frozen=True)
class Feature:
    routers: tuple[APIRouter, ...] = ()
    """Mounted under /api, for signed-in users; a route may ask for more."""
    tools: tuple[Tool[ToolContext], ...] = ()
    """What the assistant can do with this feature (see prometheus.tooling)."""
    public_routers: tuple[APIRouter, ...] = ()
    """Mounted under /api with no sign-in: each route must check its own secret."""
    endpoints: tuple[tuple[str, ASGIApp], ...] = ()
    """(path, ASGI app) pairs, which authenticate for themselves."""
    lifespan: Callable[[FastAPI], AbstractAsyncContextManager[None]] | None = None
    """Runs while the app does, for background work."""
    setup: Callable[[FastAPI, Sequence[str]], None] | None = None
    """Prepares the app as it is built, given the ids of the features that are on."""
    actions: tuple[Action, ...] = ()
    """What automation triggers can run."""
    local_mcp: Callable[[Path], list[LocalMcp]] | None = None
    """MCP servers installed on this machine, given the data folder, for the chat's agents."""
    agents: tuple[AgentPreset, ...] = ()
    """Other agents that can answer in the chat."""
    skills: Callable[[], Path] | None = None
    """A folder of skills that come with this feature, one folder with a SKILL.md each."""
    specialists: Callable[[Path], list[Specialist]] | None = None
    """Helpers the assistant can delegate to, given the data folder."""
    briefing: Callable[[Path, str], str] | None = None
    """What the agent of one chat is told besides, given the data folder and the chat's id."""


def available() -> list[str]:
    return sorted(module.name for module in iter_modules(__path__))


def load(ids: Sequence[str]) -> list[Feature]:
    unknown = set(ids) - set(available())
    if unknown:
        raise ValueError(f"Unknown feature in app.json: {', '.join(sorted(unknown))}")
    return [import_module(f"{__name__}.{feature_id}").feature for feature_id in ids]


def parts() -> list[Feature]:
    """What installed packages add whichever features are on: the `prometheus.parts` entry
    points, so that nothing here names the packages above."""
    found = sorted(entry_points(group="prometheus.parts"), key=lambda e: e.name)
    return [entry.load() for entry in found]
