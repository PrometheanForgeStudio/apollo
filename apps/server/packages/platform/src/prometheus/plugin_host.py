"""Runs the server code of approved plugins, and serves their routes.

A manifest's `server.package` is a folder of the plugin holding a Python package with a
`register(plugin)` function, which gives it routes, assistant tools and event listeners (see
prometheus.plugin_api). It is imported in the app's process, so it runs with the app's rights.
Only the files that were approved are ever imported: each is checked against its hash as it is
read, and no compiled copy is kept or used.
"""

from __future__ import annotations

import hashlib
import importlib.abc
import importlib.util
import logging
import queue
import sys
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, status
from pydantic_ai import Tool
from starlette.concurrency import run_in_threadpool
from starlette.types import ASGIApp, Receive, Scope, Send

from prometheus import events, plugins
from prometheus.auth.deps import current_user
from prometheus.events import Event
from prometheus.jobs import Job
from prometheus.plugin_api import ServerPlugin

log = logging.getLogger(__name__)

PATIENCE_SECONDS = 30.0
"""How long a plugin may take to load before it is given up on."""
# Under /api/plugins/<name>/ these are the app's.
KEPT_ROUTES = ("/files", "/approve")
WAITING_EVENTS = 1000
"""How far behind a plugin's listeners may fall before events are dropped."""


class _Approved(importlib.abc.MetaPathFinder, importlib.abc.SourceLoader):
    """Imports one plugin's package, from the approved files and nothing else."""

    def __init__(self, module: str, root: Path, package: str, files: dict[str, str]) -> None:
        self.module, self.root, self.package, self.files = module, root, package, files

    def _find(self, fullname: str) -> tuple[str, bool]:
        """(path in the plugin, is a package) of a module of this plugin."""
        parts = [self.package, *fullname.split(".")[1:]]
        base = "/".join(parts)
        if f"{base}/__init__.py" in self.files:
            return f"{base}/__init__.py", True
        if f"{base}.py" in self.files:
            return f"{base}.py", False
        raise ModuleNotFoundError(f"The plugin has no {base}.py", name=fullname)

    def find_spec(self, fullname, path=None, target=None):
        if fullname != self.module and not fullname.startswith(f"{self.module}."):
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


class PluginHost:
    def __init__(self, app: FastAPI) -> None:
        self.app = app
        self._loaded: dict[str, _Loaded] = {}
        self._lock = threading.RLock()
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

    def error(self, name: str) -> str | None:
        """Why the server part of a plugin did not start, if it was tried and failed."""
        loaded = self._loaded.get(name)
        return loaded.error if loaded else None

    def tools(self) -> list[Tool]:
        return [tool for _, loaded in sorted(self._loaded.items()) for tool in loaded.tools]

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
            self.drop(name)

    def _tell(self) -> None:
        for listener in self.changed:
            listener()

    def drop(self, name: str) -> None:
        with self._lock:
            loaded = self._loaded.pop(name, None)
            if not loaded:
                return
            wanted = str(plugins.packages(self.data_dir, name))
            if wanted in sys.path:
                sys.path.remove(wanted)  # what is imported stays until a restart
            if loaded.listeners:
                loaded.listeners.hear(None)
            if loaded.tools:
                self._tell()
            if not loaded.finder:
                return
            module = loaded.finder.module
            if loaded.finder in sys.meta_path:
                sys.meta_path.remove(loaded.finder)
            for imported in list(sys.modules):
                if imported == module or imported.startswith(f"{module}."):
                    del sys.modules[imported]

    def get(self, name: str, seen: frozenset[str] = frozenset()) -> ASGIApp | None:
        """The plugin's routes, loading it first if need be."""
        record = plugins.record(self.data_dir, name)
        if not record or not record["manifest"].get("server"):
            self.drop(name)
            return None
        with self._lock:
            loaded = self._loaded.get(name)
            if not loaded or loaded.hash != record["hash"]:
                loaded = self._load(name, record, seen | {name})
            return loaded.app if loaded else None

    def _load(self, name: str, record: dict, seen: frozenset[str]) -> _Loaded | None:
        self.drop(name)
        plugin = plugins.ready(self.data_dir, name)
        if not plugin or not plugin.server:
            return None  # changed files, or something it needs is gone
        for need in plugin.requires:
            if need.name not in seen:
                self.get(need.name, seen)
        loaded = self._loaded[name] = _Loaded(hash=record["hash"])
        # Its own names for each host: an app never gets what another one imported.
        module = f"prometheus_plugin_{name.replace('-', '_')}_{id(self):x}"
        # Its packages come after the app's own, which they never replace.
        wanted = str(plugins.packages(self.data_dir, name))
        if plugin.python and wanted not in sys.path and Path(wanted).is_dir():
            sys.path.append(wanted)
            importlib.invalidate_caches()
        loaded.finder = _Approved(
            module, plugins.folder(self.data_dir) / name, plugin.server.package, record["files"]
        )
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
            if handed.listeners:
                loaded.listeners = _Listeners(name, handed.listeners)
            if loaded.tools:
                self._tell()
        return loaded

    def _start(self, name: str, module: str, done: dict) -> None:
        try:
            handed = ServerPlugin(name=name, data_dir=self.data_dir / "plugin-data" / name)
            handed.data_dir.mkdir(parents=True, exist_ok=True)
            importlib.import_module(module).register(handed)
            for route in handed.router.routes:
                path = getattr(route, "path", "")
                if any(path == kept or path.startswith(f"{kept}/") for kept in KEPT_ROUTES):
                    raise ValueError(f"{path}: routes under {' and '.join(KEPT_ROUTES)} are kept")
            # A plugin adds tools; it does not take another's name.
            taken = {tool.name for tool in (*getattr(self.app.state, "tools", []), *self.tools())}
            for tool in handed.tools:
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
