"""What installed app plugins add to the engine: node packs, model providers and workflow templates.

The app installs a plugin, and a person approves its exact files, in `<dir>/<name>/` with the
record `<dir>/<name>.json` (the app's Settings → Plugins; docs/PLUGIN_SDK.md). The engine runs in
processes of its own, so it reads them itself: only a plugin whose files are exactly those approved
is used, and its Python is compiled from bytes that match, never from a cached file.

The Python packages a plugin asked for are in `<dir>/../plugin-packages/<name>`, where the app
installed them; they go on the path, after everything else, before its code is imported.

`plugin.json` says what the engine takes:

    "engine": {"nodes": "nodes", "models": "models", "workflows": "workflows"}

This is not `plugins`, which loads the providers a person lists in `<APP>_PLUGINS`.
"""

from __future__ import annotations

import hashlib
import importlib.abc
import importlib.util
import json
import re
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from types import ModuleType

from hephaestus import profile

MANIFEST = "plugin.json"
_REQUIRED = ("id", "name", "kind", "homepage", "capabilities", "requirements", "licences")
_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
_PACKAGE = re.compile(r"^[a-z_][a-z0-9_]{0,63}$")
_TEMPLATE = re.compile(r"^[a-z0-9][a-z0-9-]{0,54}$")


@dataclass(frozen=True)
class Plugin:
    name: str
    root: Path
    hash: str
    files: dict[str, str]
    engine: dict[str, str]

    def folder(self, key: str) -> Path | None:
        """The folder the manifest names for `key`, if it has one."""
        name = self.engine.get(key)
        return self.root / name if name and (self.root / name).is_dir() else None


def _say(name: str, problem: object) -> None:
    print(f"plugin {name}: {problem}", file=sys.stderr)  # a broken plugin never stops the engine


def folder() -> Path:
    """`<APP>_PLUGIN_DIR`, which the app sets; else where the app keeps them by default."""
    override = profile.env("PLUGIN_DIR")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".local" / "share" / profile.name() / "plugins"


def _packages(plugin: Plugin) -> Path:
    return plugin.root.parent.parent / "plugin-packages" / plugin.name


def package_folders() -> list[str]:
    """Where the approved plugins' Python packages are, for a process started without our path."""
    approved()
    return [path for path in sys.path if Path(path).parent.name == "plugin-packages"]


def _use_packages(plugin: Plugin) -> None:
    where = _packages(plugin)
    if where.is_dir() and str(where) not in sys.path:
        sys.path.append(str(where))  # after the engine's own: theirs win


def _files(root: Path) -> dict[str, str]:
    found = {}
    for path in root.rglob("*"):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise ValueError(f"{path.name} is not a plain file")
        if path.is_file():
            with path.open("rb") as file:
                found[path.relative_to(root).as_posix()] = hashlib.file_digest(file, "sha256").hexdigest()
    return found


@lru_cache(maxsize=4)
def _read(where: Path, stamp: tuple) -> tuple[Plugin, ...]:
    good: dict[str, tuple[Plugin, list]] = {}
    for name, _ in stamp:
        try:
            record = json.loads((where / f"{name}.json").read_text(encoding="utf-8"))
            root = where / name
            files = _files(root)
            if not _NAME.match(name) or files != record["files"]:
                continue  # changed since it was approved, or never was
            said = json.loads((root / MANIFEST).read_text(encoding="utf-8"))
            engine = said.get("engine") or {}
            if not all(isinstance(v, str) and _PACKAGE.match(v) for v in engine.values()):
                raise ValueError("`engine` names folders of the plugin")
            needs = [need["name"] for need in said.get("requires", [])]
            good[name] = Plugin(name, root, record["hash"], files, engine), needs
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            _say(name, e)
    # Without what it needs, a plugin is left out, and then whatever needs that one.
    while lost := [name for name, (_, needs) in good.items() if not set(needs) <= set(good)]:
        for name in lost:
            del good[name]
    # Also those with no engine part: one that has may import what they brought.
    for plugin, _ in good.values():
        _use_packages(plugin)
    return tuple(plugin for plugin, _ in good.values() if plugin.engine)


def approved() -> tuple[Plugin, ...]:
    """The plugins with an engine part whose files are as approved, by name."""
    where = folder()
    if not where.is_dir():
        return ()
    stamp = tuple(sorted((p.stem, p.stat().st_mtime_ns) for p in where.glob("*.json")))
    return _read(where, stamp)


def node_folders() -> list[Path]:
    return [found for plugin in approved() if (found := plugin.folder("nodes"))]


def approves(pack: Path, files: list[tuple[str, bytes]]) -> bool:
    """Whether these files of a node pack are the ones approved with its plugin."""
    for plugin in approved():
        nodes = plugin.folder("nodes")
        if nodes and pack.parent == nodes:
            prefix = pack.relative_to(plugin.root).as_posix()
            return bool(files) and all(
                plugin.files.get(f"{prefix}/{name}") == hashlib.sha256(content).hexdigest()
                for name, content in files
            )
    return False


class _Approved(importlib.abc.MetaPathFinder, importlib.abc.SourceLoader):
    """Imports one plugin's models package, from the approved files and nothing else."""

    def __init__(self, module: str, plugin: Plugin, package: str) -> None:
        self.module, self.plugin, self.package = module, plugin, package

    def _find(self, fullname: str) -> tuple[str, bool]:
        base = "/".join([self.package, *fullname.split(".")[1:]])
        if f"{base}/__init__.py" in self.plugin.files:
            return f"{base}/__init__.py", True
        if f"{base}.py" in self.plugin.files:
            return f"{base}.py", False
        raise ModuleNotFoundError(f"the plugin has no {base}.py", name=fullname)

    def find_spec(self, fullname, path=None, target=None):
        if fullname != self.module and not fullname.startswith(f"{self.module}."):
            return None
        # Raising, not None: nothing else may look for a file of this plugin.
        found, is_package = self._find(fullname)
        spec = importlib.util.spec_from_loader(
            fullname, self, origin=str(self.plugin.root / found), is_package=is_package
        )
        spec.has_location = True
        return spec

    def get_filename(self, fullname: str) -> str:
        return str(self.plugin.root / self._find(fullname)[0])

    def get_data(self, path: str) -> bytes:
        content = Path(path).read_bytes()
        name = Path(path).relative_to(self.plugin.root).as_posix()
        if hashlib.sha256(content).hexdigest() != self.plugin.files.get(name):
            raise ImportError(f"{name} changed since it was approved")
        return content


_imported: dict[tuple[str, str], ModuleType | None] = {}


def _import(plugin: Plugin) -> ModuleType | None:
    key = str(plugin.root), plugin.hash
    if key not in _imported:
        # Named for the files, so that another version is another module.
        name = f"{profile.name()}_plugin_{plugin.name.replace('-', '_')}_{plugin.hash[:12]}"
        finder = _Approved(name, plugin, plugin.engine["models"])
        sys.meta_path.insert(0, finder)
        try:
            _imported[key] = importlib.import_module(name)
        except (Exception, SystemExit) as e:
            _say(plugin.name, f"models not loaded: {e}")
            _imported[key] = None
    return _imported[key]


def modules() -> list[tuple[str, ModuleType]]:
    """(plugin, its models package): the module that names `PROVIDERS`, and `ROWS` and `RECIPES`
    for the Downloads tab."""
    found = [(p.name, _import(p)) for p in approved() if p.folder("models")]
    return [(name, module) for name, module in found if module]


def register_providers(registry) -> None:
    for name, module in modules():
        try:
            for cls in getattr(module, "PROVIDERS", ()):
                provider = cls()
                # One that leaves something out would break whatever lists the providers.
                missing = [a for a in _REQUIRED if not hasattr(provider, a)]
                if missing:
                    raise ValueError(f"{cls.__name__} does not say its {', '.join(missing)}")
                registry.register(provider)
        except Exception as e:
            _say(name, f"provider not registered: {e}")


def listing() -> list[ModuleType]:
    """The modules whose rows of the Downloads tab can be made."""
    found = []
    for name, module in modules():
        if hasattr(module, "ROWS"):
            try:
                for _, make in module.ROWS:
                    make()
                found.append(module)
            except Exception as e:
                _say(name, f"downloads not listed: {e}")
    return found


def templates() -> dict[str, tuple[str, str, str, dict]]:
    """Workflow templates by id, `<plugin>-<file>`, as (category, title, description, graph)."""
    found = {}
    for plugin in approved():
        where = plugin.folder("workflows")
        for path in sorted(where.glob("*.json")) if where else []:
            ident = f"{plugin.name}-{path.stem}"
            try:
                graph = json.loads(path.read_text(encoding="utf-8"))
                if not _TEMPLATE.match(ident) or not isinstance(graph.get("nodes"), list):
                    raise ValueError("a template has `nodes`, and a name of a-z, 0-9 and -")
                title = str(graph.pop("label", path.stem))
                category = str(graph.pop("category", "other"))
                description = str(graph.pop("description", ""))
                graph.pop("schema", None)
                graph.pop("id", None)
                found[ident] = category, title, description, graph
            except (OSError, ValueError, AttributeError) as e:
                _say(plugin.name, f"{path.name}: {e}")
    return found
