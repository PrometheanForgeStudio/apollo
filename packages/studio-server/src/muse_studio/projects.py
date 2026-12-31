"""Projects. A project is a folder; what the app keeps about it lives in its own folder inside,
named by the host (`home`):

    <folder>/<home>/project.json   the project's name
    <folder>/<home>/assets/        the asset library (ADR 0003, ADR 0008)
    <folder>/<home>/uploads/       files given to a pipeline from the browser

Entries saved before folders (a repository and a library folder) keep working.
"""

import hashlib
import json
import os
import re
import threading
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from hephaestus_server.host import WorkspaceError
from hephaestus_server.host import host as engine
from muse_studio.host import host

DEFAULT = "default"
_lock = threading.Lock()


class ProjectError(WorkspaceError):
    pass


def _pipeline_paths() -> dict[str, str]:
    config = engine().settings().pipeline_dir / "tools" / "config" / "project.json"
    try:
        return json.loads(config.read_text("utf-8")).get("paths") or {}
    except (OSError, ValueError):
        return {}


@dataclass(frozen=True)
class Project:
    name: str
    repo_root: Path | None
    """Where agents work: the project folder, or an older entry's repository."""
    library_override: Path | None = None
    folder: Path | None = None
    """The open folder. None for the shared library and for entries saved before folders."""

    @property
    def title(self) -> str:
        if self.folder:
            return str(marker(self.folder).get("name") or self.folder.name)
        return "Shared library" if self.name == DEFAULT else self.name

    @property
    def source_assets(self) -> Path:
        value = Path(_pipeline_paths().get("source_assets") or host().source_assets)
        value = value.expanduser()
        if not value.is_absolute():
            value = (self.repo_root or Path.home()) / value
        return value

    @property
    def library(self) -> Path:
        if self.folder:
            return self.folder / host().home / "assets"
        return self.library_override or self.source_assets / "library"

    @property
    def uploads(self) -> Path:
        if self.folder:
            return self.folder / host().home / "uploads"
        return self.source_assets / "uploads"

    def env(self) -> dict[str, str]:
        """The environment for `python -m tools` working on this project."""
        settings = engine().settings()
        return {
            **os.environ,
            "PYTHONPATH": str(settings.pipeline_dir),
            "PYTHONUNBUFFERED": "1",
            "FORCE_COLOR": "0",
            "PYTHON_COLORS": "0",
            "STUDIO_REPO_ROOT": str(self.repo_root or self.source_assets),
            f"{host().env_prefix}LIBRARY": str(self.library),
        }


def marker(folder: Path) -> dict:
    """The folder's project.json if it is the app's, else {}."""
    try:
        data = json.loads((folder / host().home / "project.json").read_text("utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) and data.get("schema") == host().project_schema else {}


def is_project(folder: Path) -> bool:
    return bool(marker(folder))


def existing_folder(path: str) -> Path:
    folder = Path(path.strip()).expanduser()
    if not path.strip() or not folder.is_absolute() or not folder.is_dir():
        raise ProjectError("Choose an existing folder (absolute path)")
    return folder.resolve()


def _prepare(folder: Path) -> None:
    """Make the app's folder inside. Refuses one that holds something else."""
    home = folder / host().home
    if not is_project(folder):
        if home.exists() and (not home.is_dir() or any(home.iterdir())):
            raise ProjectError(f"{home} already exists and isn't an {host().name} project")
        marker = {
            "schema": host().project_schema,
            "name": folder.name,
            "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        }
        home.mkdir(exist_ok=True)
        for name in host().ignore_files:
            (home / name).touch()
        (home / "project.json").write_text(json.dumps(marker, indent=2) + "\n", "utf-8")
    (home / "assets").mkdir(exist_ok=True)


def _key(folder: Path) -> str:
    """A short, readable id that stays the same for the same folder."""
    stem = re.sub(r"[^a-z0-9]+", "-", folder.name.lower()).strip("-")[:40] or "project"
    return f"{stem}-{hashlib.sha256(str(folder).encode()).hexdigest()[:8]}"


def browse(path: str | None) -> dict:
    """The folders inside one, for the Open folder dialog. Hidden ones are left out."""
    folder = existing_folder(path) if path else Path.home().resolve()
    try:
        children = sorted(
            (c for c in folder.iterdir() if not c.name.startswith(".") and c.is_dir()),
            key=lambda c: c.name.lower(),
        )
    except OSError as exc:
        raise ProjectError(f"Can't read {folder}: {exc.strerror}") from exc
    return {
        "path": str(folder),
        "parent": str(folder.parent) if folder.parent != folder else None,
        "is_project": is_project(folder),
        "folders": [{"name": c.name, "path": str(c)} for c in children],
    }


class ProjectStore:
    """`<data dir>/studio/projects.json`."""

    def __init__(self, data_dir: Path) -> None:
        self.file = data_dir.resolve() / "studio" / "projects.json"

    def _read(self) -> dict:
        try:
            data = json.loads(self.file.read_text("utf-8"))
        except (OSError, ValueError):
            data = {}
        projects = data.get("projects") or {}
        if DEFAULT not in projects:
            projects[DEFAULT] = {"repo_root": os.environ.get("STUDIO_REPO_ROOT"), "library": None}
        active = data.get("active")
        return {"active": active if active in projects else DEFAULT, "projects": projects}

    def _write(self, data: dict) -> None:
        self.file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.file.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2) + "\n", "utf-8")
        tmp.replace(self.file)

    @staticmethod
    def _project(name: str, entry: dict) -> Project:
        if entry.get("folder"):
            folder = Path(entry["folder"])
            return Project(name, folder, folder=folder)
        repo, library = entry.get("repo_root"), entry.get("library")
        # The library variable wins for the default project, as it does on the command line.
        if name == DEFAULT and not library:
            library = os.environ.get(f"{host().env_prefix}LIBRARY")
        return Project(
            name,
            Path(repo).expanduser() if repo else None,
            Path(library).expanduser() if library else None,
        )

    def all(self) -> tuple[str, list[Project]]:
        """The last opened project's name, and every project, most recently opened first."""
        data = self._read()
        entries = sorted(
            data["projects"].items(), key=lambda e: e[1].get("opened_at") or "", reverse=True
        )
        return data["active"], [self._project(n, e) for n, e in entries]

    def get(self, name: str) -> Project:
        entry = self._read()["projects"].get(name)
        if entry is None:
            raise ProjectError(f"No project called {name}")
        return self._project(name, entry)

    def active(self) -> Project:
        """The last opened one: what agents and the assistant work on."""
        return self.get(self._read()["active"])

    def open(self, path: str) -> Project:
        """Open a folder as a project, making the app's folder the first time."""
        folder = existing_folder(path)
        # Picking a project's own app folder means the project.
        if folder.name == host().home and is_project(folder.parent):
            folder = folder.parent
        try:
            _prepare(folder)
        except OSError as exc:
            raise ProjectError(f"Can't write in {folder}: {exc.strerror}") from exc
        name = _key(folder)
        self._activate(name, {"folder": str(folder)})
        return self.get(name)

    def activate(self, name: str) -> None:
        self._activate(name)

    def _activate(self, name: str, entry: dict | None = None) -> None:
        with _lock:
            data = self._read()
            if entry is not None:
                data["projects"][name] = entry
            if name not in data["projects"]:
                raise ProjectError(f"No project called {name}")
            data["projects"][name]["opened_at"] = datetime.now(UTC).isoformat()
            data["active"] = name
            self._write(data)

    def remove(self, name: str) -> None:
        """Forget a project. Its files are not touched."""
        if name == DEFAULT:
            raise ProjectError("The shared library can't be removed")
        with _lock:
            data = self._read()
            data["projects"].pop(name, None)
            self._write(data)
