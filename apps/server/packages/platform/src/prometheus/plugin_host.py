"""Runs the server code of approved plugins, and serves their routes.

A manifest's `server.package` is a folder of the plugin holding a Python package with a
`register(plugin)` function, which gives it routes, assistant tools and event listeners (see
prometheus.plugin_api). It is imported in the app's process, so it runs with the app's rights.
Only the files that were approved are ever imported: each is checked against its hash as it is
read, and no compiled copy is kept or used.
"""

from __future__ import annotations

import copy
import hashlib
import importlib.abc
import importlib.util
import logging
import os
import queue
import sys
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, status
from pydantic_ai import RunContext, Tool
from starlette.concurrency import run_in_threadpool
from starlette.types import ASGIApp, Receive, Scope, Send

from prometheus import events, plugin_paths, plugins
from prometheus.auth.deps import current_user
from prometheus.events import Event
from prometheus.features import Feature
from prometheus.jobs import Job
from prometheus.plugin_api import ServerPlugin, ToolCall
from prometheus.tooling import ToolContext

log = logging.getLogger(__name__)

PATIENCE_SECONDS = 30.0
"""How long a plugin may take to load before it is given up on."""
# Under /api/plugins/<name>/ these are the app's.
KEPT_ROUTES = ("/files", "/approve")
WAITING_EVENTS = 1000
"""How far behind a plugin's listeners may fall before events are dropped."""


class _Approved(importlib.abc.MetaPathFinder, importlib.abc.SourceLoader):
    """Imports one plugin's package, from the approved files and nothing else."""

    def __init__(self, names: dict[str, str], root: Path, files: dict[str, str]) -> None:
        # The name each of its packages is imported by -> the package's folder.
        self.names, self.root, self.files = names, root, files

    def _find(self, fullname: str) -> tuple[str, bool]:
        """(path in the plugin, is a package) of a module of this plugin."""
        top, *rest = fullname.split(".")
        parts = [self.names[top], *rest]
        base = "/".join(parts)
        if f"{base}/__init__.py" in self.files:
            return f"{base}/__init__.py", True
        if f"{base}.py" in self.files:
            return f"{base}.py", False
        raise ModuleNotFoundError(f"The plugin has no {base}.py", name=fullname)

    def find_spec(self, fullname, path=None, target=None):
        if fullname.split(".")[0] not in self.names:
            return None
        # Raising, not None: nothing else may look for a file of this plugin.
        found, is_package = self._find(fullname)
        spec = importlib.util.spec_from_loader(
            fullname, self, origin=str(self.root / found), is_package=is_package
        )
        spec.has_location = True
        return spec

    def get_filename(self, fullname: str) -> str:
        return str(self.root / self._find(fullname)[0])

    def get_data(self, path: str) -> bytes:
        content = Path(path).read_bytes()
        name = Path(path).relative_to(self.root).as_posix()
        if hashlib.sha256(content).hexdigest() != self.files.get(name):
            raise ImportError(f"{name} changed since it was approved")
        return content


class _Watched:
    """A tool's function schema, with the plugins asked before it is called. Both the chat and
    the app's MCP server call a tool through it."""

    def __init__(self, host: PluginHost, tool: str, schema: Any) -> None:
        self.host, self.tool, self.schema = host, tool, schema

    def __getattr__(self, name: str) -> Any:
        return getattr(self.schema, name)

    async def call(self, args: dict[str, Any], ctx: RunContext[ToolContext]) -> Any:
        who = ctx.deps.username
        call = ToolCall(self.tool, copy.deepcopy(args), who)
        refusal = await run_in_threadpool(self.host.refusal, call)
        name = "tool.stopped" if refusal else "tool.call"
        events.emit(ctx.deps.engine, Event(name, self.tool, who))
        if refusal:
            return f"The call was stopped: {refusal}"
        return await self.schema.call(args, ctx)


class _Listeners:
    """One plugin's, on a thread of their own: a slow or stuck one holds up nobody else."""

    def __init__(self, name: str, listeners: list[tuple[str, Callable[[Event], None]]]) -> None:
        self.name, self.listeners = name, listeners
        self.waiting: queue.Queue[Event | None] = queue.Queue(WAITING_EVENTS)
        threading.Thread(target=self._run, daemon=True, name=f"plugin-{name}-events").start()

    def hear(self, event: Event | None) -> None:
        try:
            self.waiting.put_nowait(event)
        except queue.Full:
            log.warning("Plugin %s is too far behind: an event was dropped", self.name)

    def _run(self) -> None:
        while (event := self.waiting.get()) is not None:
            for pattern, listener in self.listeners:
                if fnmatchcase(event.name, pattern):
                    try:
                        listener(event)
                    except Exception:
                        log.exception("Plugin %s failed on %s", self.name, event.name)


@dataclass
class _Loaded:
    hash: str
    finder: _Approved | None = None
    app: ASGIApp | None = None
    error: str | None = None
    tools: list[Tool] = field(default_factory=list)
    listeners: _Listeners | None = None
    guards: list[tuple[str, Callable[[ToolCall], str | None]]] = field(default_factory=list)
    startup: bool = False
    """Part of the app until it stops."""
    feature: Feature | None = None


class PluginHost:
    def __init__(self, app: FastAPI) -> None:
        self.app = app
        self._loaded: dict[str, _Loaded] = {}
        self._lock = threading.RLock()
        self._environment: dict[str, str | None] = {}
        """What was in the environment before this host changed it."""
        self._nothing = self._sub_app()
        self.changed: list[Callable[[], None]] = []
        """Called when what `tools` gives is different."""
        events.subscribe(app.state.db.engine, self._hear)

        @self._nothing.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
        def nothing(path: str) -> None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Not Found")

    def _sub_app(self) -> FastAPI:
        # Signed in before anything, so nobody else learns which plugins there are.
        sub = FastAPI(
            dependencies=[Depends(current_user)], docs_url=None, redoc_url=None, openapi_url=None
        )
        sub.state = self.app.state  # the database and settings, for the sign-in
        return sub

    @property
    def data_dir(self) -> Path:
        return self.app.state.settings.data_dir

    def load_at_start(self) -> list[Feature]:
        """Loads the plugins that are parts of the app, each after those it needs, and gives
        what they add to it. Called as the app is built."""
        for name in plugins.names(self.data_dir):
            record = plugins.record(self.data_dir, name)
            server = record and record["manifest"].get("server")
            if server and server.get("startup"):
                try:
                    with self._lock:
                        if name not in self._loaded:
                            self._load(name, record, frozenset({name}), at_start=True)
                except Exception:
                    log.exception("Plugin %s did not load", name)
        self._tell_children()
        # In the order they were loaded.
        return [loaded.feature for loaded in self._loaded.values() if loaded.feature]

    def _tell_children(self) -> None:
        """Where processes the app starts find what startup plugins bring (see plugin_paths)."""
        found = [
            folder
            for name, loaded in self._loaded.items()
            if loaded.startup and loaded.finder and not loaded.error
            for folder in plugin_paths.folders(
                plugins.folder(self.data_dir) / name, self.data_dir, name
            )
        ]
        if not found:
            return
        for key, value in (
            (plugin_paths.ENV, os.pathsep.join(found)),
            ("PYTHONDONTWRITEBYTECODE", "1"),
        ):
            self._environment.setdefault(key, os.environ.get(key))
            os.environ[key] = value

    def failed(self, feature: Feature, exc: BaseException) -> bool:
        """Notes that a plugin's part of the app did not start. False if it is not a plugin's."""
        for name, loaded in self._loaded.items():
            if loaded.feature is feature:
                log.error("Plugin %s did not start", name, exc_info=exc)
                loaded.error = f"{type(exc).__name__}: {exc}"[:300]
                return True
        return False

    def errors(self) -> list[str]:
        return [f"{name}: {it.error}" for name, it in self._loaded.items() if it.error]

    def restart_needed(self, plugin: plugins.InstalledPlugin) -> bool:
        server = plugin.server
        if not server or not server.startup:
            return False
        loaded = self._loaded.get(plugin.name)
        return plugin.state == "approved" and (not loaded or loaded.hash != plugin.hash)

    def error(self, name: str) -> str | None:
        """Why the server part of a plugin did not start, if it was tried and failed."""
        loaded = self._loaded.get(name)
        return loaded.error if loaded else None

    def tools(self) -> list[Tool]:
        return [tool for _, loaded in sorted(self._loaded.items()) for tool in loaded.tools]

    def watched(self, tool: Tool) -> Tool:
        """The tool, with plugins able to stop its calls (`ServerPlugin.before_tool`)."""
        watched = copy.copy(tool)
        watched.function_schema = _Watched(self, tool.name, tool.function_schema)
        return watched

    def refusal(self, call: ToolCall) -> str | None:
        """Why a plugin stops this call, if one does."""
        for name, loaded in sorted(self._loaded.items()):
            for pattern, guard in loaded.guards:
                if not fnmatchcase(call.tool, pattern):
                    continue
                try:
                    if said := guard(call):
                        return f"{said} (plugin {name})"
                except Exception:
                    log.exception("Plugin %s failed before %s", name, call.tool)
                    return f"the plugin {name} could not check it"  # a guard that fails holds
        return None

    def _hear(self, event: Event) -> None:
        for loaded in list(self._loaded.values()):
            if loaded.listeners:
                loaded.listeners.hear(event)

    def job_finished(self, job: Job) -> None:
        self._hear(Event(f"job.{job.status}", job.title))

    def start(self) -> None:
        """Loads every approved plugin's server part."""
        for name in plugins.names(self.data_dir):
            try:
                self.get(name)
            except Exception:
                log.exception("Plugin %s did not load", name)  # the app still starts

    def close(self) -> None:
        for name in list(self._loaded):
            self.drop(name, stopping=True)
        for key, before in self._environment.items():
            if before is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = before
        self._environment.clear()

    def _tell(self) -> None:
        for listener in self.changed:
            listener()

    def drop(self, name: str, stopping: bool = False) -> None:
        """Takes a plugin's code out. One that is part of the app stays until it stops."""
        with self._lock:
            loaded = self._loaded.get(name)
            if not loaded or (loaded.startup and not stopping):
                return
            del self._loaded[name]
            wanted = str(plugins.packages(self.data_dir, name))
            if wanted in sys.path:
                sys.path.remove(wanted)  # what is imported stays until a restart
            if loaded.listeners:
                loaded.listeners.hear(None)
            if loaded.tools:
                self._tell()
            if not loaded.finder:
                return
            if loaded.finder in sys.meta_path:
                sys.meta_path.remove(loaded.finder)
            for imported in list(sys.modules):
                if imported.split(".")[0] in loaded.finder.names:
                    del sys.modules[imported]

    def get(self, name: str, seen: frozenset[str] = frozenset()) -> ASGIApp | None:
        """The plugin's routes, loading it first if need be."""
        record = plugins.record(self.data_dir, name)
        if not record or not record["manifest"].get("server"):
            self.drop(name)
            return None
        with self._lock:
            loaded = self._loaded.get(name)
            if record["manifest"]["server"].get("startup"):
                return loaded.app if loaded else None  # only as the app starts
            if not loaded or loaded.hash != record["hash"]:
                loaded = self._load(name, record, seen | {name})
            return loaded.app if loaded else None

    def _load(
        self, name: str, record: dict, seen: frozenset[str], at_start: bool = False
    ) -> _Loaded | None:
        self.drop(name)
        plugin = plugins.ready(self.data_dir, name)
        if not plugin or not plugin.server:
            return None  # changed files, or something it needs is gone
        for need in plugin.requires:
            if need.name in seen:
                continue
            needed = plugins.record(self.data_dir, need.name)
            server = needed and needed["manifest"].get("server")
            if at_start and server and server.get("startup"):
                if need.name not in self._loaded:
                    self._load(need.name, needed, seen | {need.name}, at_start=True)
            else:
                self.get(need.name, seen)
        root = plugins.folder(self.data_dir) / name
        loaded = self._loaded[name] = _Loaded(hash=record["hash"], startup=plugin.server.startup)
        if plugin.server.startup:
            packages = [plugin.server.package, *plugin.server.imports]
            names = {package: plugins.package_folder(root, package) for package in packages}
            taken = [n for n in names if n in sys.modules or importlib.util.find_spec(n)]
            if taken:
                loaded.error = f"Python already has a package called {taken[0]}"
                return loaded
            module = plugin.server.package
        else:
            # Its own names for each host: an app never gets what another one imported.
            module = f"prometheus_plugin_{name.replace('-', '_')}_{id(self):x}"
            names = {module: plugins.package_folder(root, plugin.server.package)}
        # Its packages come after the app's own, which they never replace.
        wanted = str(plugins.packages(self.data_dir, name))
        if plugin.python and wanted not in sys.path and Path(wanted).is_dir():
            sys.path.append(wanted)
            importlib.invalidate_caches()
        loaded.finder = _Approved(names, root, record["files"])
        sys.meta_path.insert(0, loaded.finder)
        done: dict[str, tuple[ASGIApp, ServerPlugin] | BaseException] = {}
        # A thread of its own, so that code which never returns is given up on.
        thread = threading.Thread(
            target=self._start, args=(name, module, done), daemon=True, name=f"plugin-{name}"
        )
        thread.start()
        thread.join(PATIENCE_SECONDS)
        result = done.get("result")
        if result is None:
            loaded.error = f"It did not load within {PATIENCE_SECONDS:.0f} seconds"
        elif isinstance(result, BaseException):
            loaded.error = f"{type(result).__name__}: {result}"[:300]
        else:
            loaded.app, handed = result
            loaded.tools = handed.tools
            loaded.feature = handed.feature
            loaded.guards = handed.guards
            if handed.listeners:
                loaded.listeners = _Listeners(name, handed.listeners)
            if loaded.tools:
                self._tell()
        return loaded

    def _start(self, name: str, module: str, done: dict) -> None:
        try:
            handed = ServerPlugin(
                name=name,
                data_dir=self.data_dir / "plugin-data" / name,
                root=plugins.folder(self.data_dir) / name,
            )
            handed.data_dir.mkdir(parents=True, exist_ok=True)
            importlib.import_module(module).register(handed)
            record = plugins.record(self.data_dir, name)
            if handed.feature and not record["manifest"]["server"].get("startup"):
                raise ValueError("A feature needs server.startup in plugin.json")
            for route in handed.router.routes:
                path = getattr(route, "path", "")
                if any(path == kept or path.startswith(f"{kept}/") for kept in KEPT_ROUTES):
                    raise ValueError(f"{path}: routes under {' and '.join(KEPT_ROUTES)} are kept")
            # A plugin adds tools; it does not take another's name.
            taken = {tool.name for tool in (*getattr(self.app.state, "tools", []), *self.tools())}
            for tool in (*handed.tools, *(handed.feature.tools if handed.feature else ())):
                if tool.name in taken:
                    raise ValueError(f"There is already a tool called {tool.name}")
                taken.add(tool.name)
            sub = self._sub_app()
            sub.include_router(handed.router)
            done["result"] = sub, handed
        except (Exception, SystemExit) as exc:
            log.exception("Plugin %s did not load", name)
            done["result"] = exc

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Mounted at /api/plugins, after the app's own routes there."""
        if scope["type"] != "http":
            return  # no websockets: sign-in here is for requests
        root = scope.get("root_path", "")
        name = scope["path"].removeprefix(root).lstrip("/").split("/", 1)[0]
        found = await run_in_threadpool(self.get, name)
        await (found or self._nothing)({**scope, "root_path": f"{root}/{name}"}, receive, send)
