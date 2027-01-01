"""Plugins: a folder with a `plugin.json`, fetched from a Git address at a tag or commit.

A plugin runs with the app's rights, so nothing of one is used until a person has seen what it
is and approved those exact files, by their hash. Nothing here runs or imports anything:
see prometheus.plugin_host for that.

    <data>/plugins/<name>/            the files
    <data>/plugins/<name>.json        where they came from and what was approved
    <data>/plugin-packages/<name>/    the Python packages it asked for
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import stat
import subprocess
import sys
import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, Field, ValidationError

SDK = 1
"""The version of what a plugin is written against."""
MANIFEST = "plugin.json"
NAME = r"^[a-z0-9][a-z0-9-]{0,63}$"
VERSION = r"^\d{1,6}\.\d{1,6}\.\d{1,6}$"
MAX_BYTES = 200 * 1024 * 1024
MAX_FILES = 5000
MAX_PLUGINS = 20
"""How many one install may bring."""
# A package at one version, never an option or an address of somewhere else.
PYTHON_PIN = r"^[A-Za-z0-9][A-Za-z0-9._-]*(\[[A-Za-z0-9,._-]+\])?==[A-Za-z0-9.+!_-]+$"
WEB_PATH = r"^/(?:[a-z0-9-]+/)*$"
# Where a plugin is removed, and where plugin pages are shown: no plugin takes these.
KEPT_PAGES = {"/settings/plugins/", "/p/"}

log = logging.getLogger(__name__)

_lock = threading.Lock()


class PluginError(ValueError):
    """Why something could not be done, in words for the person."""


class PluginRequirement(BaseModel):
    name: str = Field(pattern=NAME)
    version: str = Field(pattern=VERSION)
    """The oldest that will do, of the same major version."""
    address: str = ""
    """Where to get it. Without one it has to be installed first."""
    ref: str = ""
    """The tag or commit to get. By default the tag `v<version>`."""


class PluginWeb(BaseModel):
    """The manifest's `web`: what the app in the browser loads."""

    script: str = Field(max_length=200)
    """A path in the plugin, run in the app."""
    style: str | None = Field(default=None, max_length=200)
    """A stylesheet of it, already scoped to the plugin."""
    replaces: list[Annotated[str, Field(pattern=WEB_PATH, max_length=200)]] = []
    """The built-in pages it takes the place of, so that they don't flash first."""


class PluginServer(BaseModel):
    """The manifest's `server`: what the app's process runs. See prometheus.plugin_host."""

    package: str = Field(pattern=r"^[a-z_][a-z0-9_]{0,63}$")
    """A folder of the plugin holding a Python package with `register(plugin)`."""
    startup: bool = False
    """Loaded as the app starts, as one of its own parts: `register` may give it a `Feature`,
    and a change takes a restart."""
    imports: list[Annotated[str, Field(pattern=r"^[a-z_][a-z0-9_]{0,63}$")]] = Field(
        default=[], max_length=20
    )
    """More folders of Python packages, which with `package` are imported by their own names.
    Only for a plugin loaded at startup."""


class PluginPython(BaseModel):
    """The manifest's `python`: packages its server or engine code imports."""

    requirements: list[Annotated[str, Field(pattern=PYTHON_PIN, max_length=200)]] = Field(
        default=[], max_length=100
    )


class PluginManifest(BaseModel):
    """What every plugin says about itself. Each reader takes its own sections and ignores
    the rest, so unknown keys are fine."""

    name: str = Field(pattern=NAME)
    title: str = Field(min_length=1, max_length=100)
    version: str = Field(pattern=VERSION)
    description: str = Field(default="", max_length=1000)
    sdk: int = SDK
    requires: list[PluginRequirement] = []
    web: PluginWeb | None = None
    server: PluginServer | None = None
    python: PluginPython | None = None
    licence: str = Field(default="", max_length=200)


class InstalledPlugin(PluginManifest):
    address: str
    ref: str
    commit: str
    hash: str
    """Of the files as they are now."""
    state: Literal["approved", "changed"]
    error: str | None = None
    """Why its server part did not start."""
    restart: bool = False
    """The app has to start again to run its server part as it is now."""


class PluginWebEntry(PluginWeb):
    """What the app needs to load a plugin."""

    name: str
    title: str
    hash: str


class PluginPart(PluginManifest):
    """One plugin an install would add."""

    address: str
    ref: str
    commit: str
    files: int
    bytes: int
    installed_version: str | None
    other: list[str]
    """Manifest keys the app itself does not read: what its packages may take from it."""


class PluginPlan(PluginPart):
    """What installing would add, to be read before it is approved."""

    hash: str
    """Of the files of everything here: what is approved."""
    also: list[PluginPart]
    """The plugins it needs that are not here yet."""
    missing: list[PluginRequirement]
    """The ones it needs and does not say where to get."""


def folder(data_dir: Path) -> Path:
    return data_dir / "plugins"


def _writable(function: Callable[[str], None], path: str, _error: object) -> None:
    os.chmod(path, stat.S_IWRITE)  # Windows leaves Git's objects read-only
    function(path)


def _remove(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path, onexc=_writable)


def _git(*args: str, cwd: Path) -> str:
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_ALLOW_PROTOCOL": "https:ssh:file"}
    try:
        done = subprocess.run(
            # No links: a plugin's files are only the ones in its folder.
            ["git", "-c", "core.symlinks=false", "-c", "core.autocrlf=false", *args],
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            timeout=600,
        )
    except FileNotFoundError as exc:
        raise PluginError("Git is not installed on the server") from exc
    except subprocess.TimeoutExpired as exc:
        raise PluginError("Git took too long") from exc
    if done.returncode:
        raise PluginError(f"Git: {done.stderr.strip()[-300:]}")
    return done.stdout.strip()


def _fetch(address: str, ref: str, into: Path) -> str:
    """The files of `ref` in `into`, without Git's own folder. Returns the commit."""
    if address.startswith("-") or ref.startswith("-"):
        raise PluginError("That is not a repository address")
    _git("clone", "--quiet", "--no-checkout", "--", address, str(into), cwd=into.parent)
    # A branch moves, so only a tag or a whole commit will do.
    wanted = ref if re.fullmatch(r"[0-9a-f]{40}", ref) else f"refs/tags/{ref}"
    try:
        commit = _git("rev-parse", "--verify", "--quiet", f"{wanted}^{{commit}}", cwd=into)
    except PluginError as exc:
        raise PluginError(f"{ref} is not a tag or a commit of that repository") from exc
    _git("checkout", "--quiet", "--detach", commit, cwd=into)
    _remove(into / ".git")
    return commit


def _digest(root: Path) -> tuple[str, dict[str, str], int]:
    """(hash, each file's hash, bytes) of everything under `root`."""
    entries = sorted(
        (path.relative_to(root).as_posix(), path) for path in root.rglob("*") if not path.is_dir()
    )
    if len(entries) > MAX_FILES:
        raise PluginError(f"A plugin may hold {MAX_FILES} files at most")
    whole, size, each = hashlib.sha256(), 0, {}
    for name, path in entries:
        if path.is_symlink() or not path.is_file():
            raise PluginError(f"{name} is not a plain file")
        size += path.stat().st_size
        if size > MAX_BYTES:
            raise PluginError(f"A plugin may be {MAX_BYTES // 1024 // 1024} MB at most")
        with path.open("rb") as file:
            content = hashlib.file_digest(file, "sha256").hexdigest()
        each[name] = content
        whole.update(f"{name}\0{content}\n".encode())
    return whole.hexdigest(), each, size


def _manifest(root: Path) -> PluginManifest:
    try:
        manifest = PluginManifest.model_validate_json((root / MANIFEST).read_bytes())
    except FileNotFoundError as exc:
        raise PluginError(f"There is no {MANIFEST} there") from exc
    except ValidationError as exc:
        first = exc.errors()[0]
        where = ".".join(str(part) for part in first["loc"])
        raise PluginError(f"{MANIFEST}: {where}: {first['msg']}") from exc
    if manifest.sdk != SDK:
        raise PluginError(f"It needs plugin SDK {manifest.sdk}; this app has {SDK}")
    if web := manifest.web:
        # The whole path is looked up among the approved files, so only a file in the
        # plugin can ever be served.
        for key, path in (("script", web.script), ("style", web.style)):
            if path is not None and (".." in Path(path).parts or not (root / path).is_file()):
                raise PluginError(f"{MANIFEST}: web.{key}: {path} is not a file of it")
        if taken := KEPT_PAGES.intersection(web.replaces):
            raise PluginError(f"{MANIFEST}: web.replaces: {min(taken)} cannot be replaced")
    if (server := manifest.server) and not (root / server.package / "__init__.py").is_file():
        raise PluginError(f"{MANIFEST}: server.package: {server.package} has no __init__.py")
    if server and server.imports:
        if not server.startup:
            raise PluginError(f"{MANIFEST}: server.imports: only with server.startup")
        for package in server.imports:
            if not (root / package / "__init__.py").is_file():
                raise PluginError(f"{MANIFEST}: server.imports: {package} has no __init__.py")
    return manifest


def _records(data_dir: Path) -> dict[str, dict]:
    root, found = folder(data_dir), {}
    for path in sorted(root.glob("*.json")) if root.is_dir() else []:
        try:
            found[path.stem] = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue  # unreadable means nobody has approved
    return found


def _save(data_dir: Path, name: str, record: dict) -> None:
    part = folder(data_dir) / f"{name}.tmp"
    part.write_text(json.dumps(record, indent=2), encoding="utf-8")
    part.replace(folder(data_dir) / f"{name}.json")


def installed(data_dir: Path) -> list[InstalledPlugin]:
    out = []
    for name, record in _records(data_dir).items():
        root = folder(data_dir) / name
        try:
            digest = _digest(root)[0]
            manifest = _manifest(root)
        except (PluginError, OSError):
            digest, manifest = "", None
        # The manifest of changed files is not to be believed, so what was approved is shown.
        approved = manifest is not None and digest == record["hash"]
        shown = manifest if approved else PluginManifest.model_validate(record["manifest"])
        out.append(
            InstalledPlugin(
                **shown.model_dump(),
                address=record["address"],
                ref=record["ref"],
                commit=record["commit"],
                hash=digest,
                state="approved" if approved else "changed",
            )
        )
    return out


def _numbers(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def _meets(version: str | None, need: PluginRequirement) -> bool:
    if version is None:
        return False
    got, wanted = _numbers(version), _numbers(need.version)
    return got[0] == wanted[0] and got >= wanted


def _missing(data_dir: Path, manifest: PluginManifest) -> list[PluginRequirement]:
    have = {p.name: p.version for p in installed(data_dir) if p.state == "approved"}
    return [need for need in manifest.requires if not _meets(have.get(need.name), need)]


@dataclass
class _Staged:
    manifest: PluginManifest
    digest: str
    files: int
    bytes: int
    source: dict[str, str]
    folder: Path


def _stage(staging: Path, number: int, address: str, ref: str) -> _Staged:
    """One plugin fetched into a folder of its own."""
    place = staging / str(number)
    place.mkdir()
    commit = _fetch(address, ref, place / "files")
    manifest = _manifest(place / "files")
    digest, files, size = _digest(place / "files")
    source = {"address": address, "ref": ref, "commit": commit}
    (place / "source.json").write_text(json.dumps(source), encoding="utf-8")
    return _Staged(manifest, digest, len(files), size, source, place)


def _gather(data_dir: Path, staging: Path, root: _Staged) -> tuple[list[_Staged], list]:
    """(`root` and what it needs that is not here, what has no address to get it from).
    Raises when no one version of a plugin would do for all that need it."""
    here = {p.name: p for p in installed(data_dir)}
    chosen = {root.manifest.name: root}
    missing: list[PluginRequirement] = []
    waiting = [(root.manifest, need) for need in root.manifest.requires]
    number = 0
    while waiting:
        asking, need = waiting.pop(0)
        staged, there = chosen.get(need.name), here.get(need.name)
        version = staged.manifest.version if staged else there.version if there else None
        if _meets(version, need) and (staged or there.state == "approved"):
            continue
        if version and _numbers(version)[0] != _numbers(need.version)[0]:
            raise PluginError(
                f"{asking.title} needs {need.name} {need.version}, "
                f"and {need.name} {version} is a different major version"
            )
        if staged is root:  # what was asked for is not swapped for another
            raise PluginError(
                f"{asking.title} needs {need.name} {need.version}, newer than the one asked for"
            )
        if not need.address:
            missing.append(need)
            continue
        number += 1
        if number >= MAX_PLUGINS:
            raise PluginError(f"It needs more than {MAX_PLUGINS} plugins")
        found = _stage(staging, number, need.address, need.ref or f"v{need.version}")
        got = found.manifest
        if got.name != need.name or not _meets(got.version, need):
            raise PluginError(
                f"{asking.title} needs {need.name} {need.version}, "
                f"and {need.address} gave {got.name} {got.version}"
            )
        if staged:
            _remove(staged.folder)  # `install` takes all that is staged
        chosen[got.name] = found
        waiting += [(got, more) for more in got.requires]
    # What is replaced must still do for the installed plugins that need it.
    for plugin in here.values():
        for need in plugin.requires:
            new = chosen.get(need.name)
            if plugin.name not in chosen and new and not _meets(new.manifest.version, need):
                raise PluginError(
                    f"{plugin.title} needs {need.name} {need.version}; "
                    f"this would put in {new.manifest.version}"
                )
    return list(chosen.values()), missing


def _approval(staged: list[_Staged]) -> str:
    """One hash for all that would be installed: a single plugin's is its own."""
    if len(staged) == 1:
        return staged[0].digest
    each = sorted(f"{s.manifest.name}\0{s.digest}\n" for s in staged)
    return hashlib.sha256("".join(each).encode()).hexdigest()


def _part(data_dir: Path, staged: _Staged) -> PluginPart:
    manifest = staged.manifest
    before = _records(data_dir).get(manifest.name)
    said = json.loads((staged.folder / "files" / MANIFEST).read_text(encoding="utf-8"))
    return PluginPart(
        **manifest.model_dump(),
        **staged.source,
        files=staged.files,
        bytes=staged.bytes,
        installed_version=before["manifest"]["version"] if before else None,
        other=sorted(set(said) - set(PluginManifest.model_fields)),
    )


def inspect(data_dir: Path, address: str, ref: str) -> PluginPlan:
    """Fetches a plugin, and those it needs, to one side and says what they are. `install`
    takes it from there."""
    with _lock:
        staging = folder(data_dir) / ".staging"
        _remove(staging)  # one at a time; what was never approved is not kept
        staging.mkdir(parents=True)
        root = _stage(staging, 0, address, ref)
        staged, missing = _gather(data_dir, staging, root)
        return PluginPlan(
            **_part(data_dir, root).model_dump(),
            hash=_approval(staged),
            also=[_part(data_dir, s) for s in staged[1:]],
            missing=missing,
        )


def _staged(staging: Path) -> list[_Staged]:
    """What `inspect` left, as it is on disk now."""
    out = []
    for place in sorted(staging.iterdir(), key=lambda p: int(p.name)) if staging.is_dir() else []:
        digest, files, size = _digest(place / "files")
        source = json.loads((place / "source.json").read_text(encoding="utf-8"))
        manifest = _manifest(place / "files")
        out.append(_Staged(manifest, digest, len(files), size, source, place))
    return out


def _installer() -> list[str]:
    if uv := shutil.which("uv"):
        return [uv, "pip", "install", "--python", sys.executable]
    return [sys.executable, "-m", "pip", "install"]


def _install_python(manifest: PluginManifest, into: Path) -> None:
    """Its Python packages into a folder of its own. Only built packages (wheels): installing
    one that has to be built would run its script."""
    if not manifest.python or not manifest.python.requirements:
        return
    command = [*_installer(), "--only-binary=:all:", "--target", str(into)]
    try:
        done = subprocess.run(
            [*command, *manifest.python.requirements],
            capture_output=True,
            text=True,
            timeout=900,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise PluginError(f"{manifest.title}: its Python packages did not install: {exc}") from exc
    if done.returncode:
        raise PluginError(
            f"{manifest.title}: its Python packages did not install: {done.stderr.strip()[-600:]}"
        )


def packages(data_dir: Path, name: str) -> Path:
    return data_dir / "plugin-packages" / name


def _put_packages(data_dir: Path, name: str, built: Path) -> None:
    target = packages(data_dir, name)
    _remove(target)
    if built.is_dir():
        target.parent.mkdir(parents=True, exist_ok=True)
        built.rename(target)


def _in_order(staged: list[_Staged]) -> list[_Staged]:
    """Each after those it needs."""
    waiting, done, out = list(staged), set(), []
    names = {s.manifest.name for s in staged}
    while waiting:
        ready = [
            s
            for s in waiting
            if all(n.name in done or n.name not in names for n in s.manifest.requires)
        ] or waiting  # they need one another
        for item in list(ready):
            waiting.remove(item)
            done.add(item.manifest.name)
            out.append(item)
    return out


def install(data_dir: Path, digest: str) -> list[str]:
    """Puts in the inspected plugin and what it brings, whose files have this hash, as
    approved. Returns their names, each after those it needs."""
    with _lock:
        staging = folder(data_dir) / ".staging"
        staged = _staged(staging)
        if not staged or _approval(staged) != digest:
            raise PluginError("Look at the plugin again: what you approved is no longer there")
        missing = []
        here = {p.name: p.version for p in installed(data_dir) if p.state == "approved"}
        here |= {s.manifest.name: s.manifest.version for s in staged}
        for item in staged:
            missing += [n for n in item.manifest.requires if not _meets(here.get(n.name), n)]
        if missing:
            names = ", ".join(sorted({f"{m.name} {m.version}" for m in missing}))
            raise PluginError(f"Install what it needs first: {names}")
        staged = _in_order(staged)
        # Everything that can fail, before anything is put in.
        for item in staged:
            _install_python(item.manifest, item.folder / "packages")
        for item in staged:
            name = item.manifest.name
            target = folder(data_dir) / name
            _remove(target)
            (item.folder / "files").rename(target)
            _put_packages(data_dir, name, item.folder / "packages")
            _record(data_dir, item.manifest, target, item.source)
        _remove(staging)
        return [s.manifest.name for s in staged]


def _record(data_dir: Path, manifest: PluginManifest, root: Path, source: dict) -> None:
    digest, files, _size = _digest(root)
    _save(
        data_dir,
        manifest.name,
        {
            **{key: source[key] for key in ("address", "ref", "commit")},
            "hash": digest,
            "files": files,
            "approved_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "manifest": manifest.model_dump(),
        },
    )


def names(data_dir: Path) -> list[str]:
    return list(_records(data_dir))


def record(data_dir: Path, name: str) -> dict | None:
    """What was approved of an installed plugin."""
    return _records(data_dir).get(name)


def ready(data_dir: Path, name: str) -> InstalledPlugin | None:
    """The plugin, if its files are as approved and what it needs is there."""
    plugin = next((p for p in installed(data_dir) if p.name == name), None)
    if plugin and plugin.state == "approved" and not _missing(data_dir, plugin):
        return plugin
    return None


def web_entries(data_dir: Path) -> list[PluginWebEntry]:
    """The approved plugins with web code, each after those it needs. One that misses
    a requirement is left out."""
    waiting = [p for p in installed(data_dir) if p.state == "approved"]
    have: set[str] = set()
    out = []
    while ready := [p for p in waiting if all(need.name in have for need in p.requires)]:
        for plugin in ready:
            have.add(plugin.name)
            waiting.remove(plugin)
            if plugin.web and not _missing(data_dir, plugin):
                out.append(
                    PluginWebEntry(
                        **plugin.web.model_dump(),
                        name=plugin.name,
                        title=plugin.title,
                        hash=plugin.hash,
                    )
                )
    return out


def read(data_dir: Path, name: str, path: str) -> bytes | None:
    """A file of a plugin, only if it is still the one that was approved."""
    record = _records(data_dir).get(name)
    wanted = record.get("files", {}).get(path) if record else None
    if wanted is None:
        return None
    try:
        content = (folder(data_dir) / name / path).read_bytes()
    except OSError:
        return None
    return content if hashlib.sha256(content).hexdigest() == wanted else None


def _known(data_dir: Path, name: str) -> dict:
    record = _records(data_dir).get(name)
    if record is None:
        raise PluginError(f"{name} is not installed")
    return record


def approve(data_dir: Path, name: str, digest: str) -> None:
    """Approves files that changed after they were installed."""
    with _lock:
        record = _known(data_dir, name)
        root = folder(data_dir) / name
        manifest = _manifest(root)
        if _digest(root)[0] != digest or manifest.name != name:
            raise PluginError("The files changed again: look at the plugin once more")
        if manifest.python != PluginManifest.model_validate(record["manifest"]).python:
            staging = folder(data_dir) / ".staging"
            _remove(staging)
            _install_python(manifest, staging / "packages")
            _put_packages(data_dir, name, staging / "packages")
            _remove(staging)
        _record(data_dir, manifest, root, record)


def remove(data_dir: Path, name: str) -> None:
    """Takes a plugin out. What it wrote elsewhere in the data folder stays."""
    with _lock:
        _known(data_dir, name)
        users = [
            p.title for p in installed(data_dir) if any(need.name == name for need in p.requires)
        ]
        if users:
            raise PluginError(f"{', '.join(users)} needs it")
        _remove(folder(data_dir) / name)
        _remove(packages(data_dir, name))
        (folder(data_dir) / f"{name}.json").unlink()


LEFT_OUT = shutil.ignore_patterns(".git", "node_modules", "__pycache__", ".venv")


def link(data_dir: Path, source: Path) -> str:
    """For whoever is writing a plugin: takes it from a folder as it is now, approved, with no
    tag to make. Only what starts the server names the folder. Returns the plugin's name."""
    source = source.expanduser().resolve()
    with _lock:
        staging = folder(data_dir) / ".staging"
        _remove(staging)
        shutil.copytree(source, staging / "files", ignore=LEFT_OUT, symlinks=True)
        manifest = _manifest(staging / "files")
        name = manifest.name
        before = _records(data_dir).get(name)
        python = before and PluginManifest.model_validate(before["manifest"]).python
        if manifest.python != python:
            _install_python(manifest, staging / "packages")
            _put_packages(data_dir, name, staging / "packages")
        target = folder(data_dir) / name
        _remove(target)
        (staging / "files").rename(target)
        _record(data_dir, manifest, target, {"address": str(source), "ref": "dev", "commit": ""})
        _remove(staging)
        return name


def bundled(data_dir: Path, wanted: list[dict[str, str]]) -> list[str]:
    """Installs what the app ships with (`plugins` in app.json), each pinned by the hash of its
    files. Once for each `ref`: a plugin someone removes stays removed until the app ships
    another one. Returns why any was not installed."""
    state = data_dir / "plugins-bundled.json"
    try:
        done = json.loads(state.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        done = {}
    failed = []
    for entry in wanted:
        address, ref = entry["address"], entry["ref"]
        if done.get(address) == ref:
            continue
        try:
            plan = inspect(data_dir, address, ref)
            if plan.hash != entry["hash"]:
                raise PluginError("Its files are not the ones the app was made with")
            newer = plan.installed_version and _numbers(plan.installed_version) > _numbers(
                plan.version
            )
            if not newer:
                install(data_dir, plan.hash)
        except (PluginError, OSError) as exc:
            # Tried again at the next start.
            log.exception("The bundled plugin at %s was not installed", address)
            failed.append(f"{address} ({ref}): {exc}")
            continue
        done[address] = ref
        data_dir.mkdir(parents=True, exist_ok=True)
        state.write_text(json.dumps(done, indent=2), encoding="utf-8")
    return failed
