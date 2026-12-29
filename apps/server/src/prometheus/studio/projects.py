"""Projects. A project is a folder; what Apollo keeps about it lives in `<folder>/apollo/`.

    <folder>/apollo/project.json   the project's name
    <folder>/apollo/.gdignore      keeps Godot from importing every asset version
    <folder>/apollo/assets/        the asset library (ADR 0003, ADR 0008)
    <folder>/apollo/uploads/       files given to a pipeline from the browser

Entries saved before folders (a game repository and a library folder) keep working.
"""

import hashlib
import json
import os
import re
import shutil
import threading
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from prometheus.studio.env import pipeline_settings

DEFAULT = "default"
HOME = "apollo"
"""The folder inside a project that holds what Apollo keeps about it."""
SCHEMA = "apollo.project/1"
_lock = threading.Lock()


class ProjectError(ValueError):
    pass


def _pipeline_paths() -> dict[str, str]:
    config = pipeline_settings().pipeline_dir / "tools" / "config" / "project.json"
    try:
        return json.loads(config.read_text("utf-8")).get("paths") or {}
    except (OSError, ValueError):
        return {}


@dataclass(frozen=True)
class Project:
    name: str
    repo_root: Path | None
    """Where agents work: the project folder, or an older entry's game repository."""
    library_override: Path | None = None
    folder: Path | None = None
    """The open folder. None for the shared library and for entries saved before folders."""

    @property
    def title(self) -> str:
        if self.folder:
            return str(_marker(self.folder).get("name") or self.folder.name)
        return "Shared library" if self.name == DEFAULT else self.name

    @property
    def source_assets(self) -> Path:
        value = Path(_pipeline_paths().get("source_assets") or "~/apollo/source-assets")
        value = value.expanduser()
        if not value.is_absolute():
            value = (self.repo_root or Path.home()) / value
        return value

    @property
    def library(self) -> Path:
        if self.folder:
            return self.folder / HOME / "assets"
        return self.library_override or self.source_assets / "library"

    @property
    def uploads(self) -> Path:
        return self.folder / HOME / "uploads" if self.folder else self.source_assets / "uploads"

    def env(self) -> dict[str, str]:
        """The environment for `python -m tools` working on this project."""
        settings = pipeline_settings()
        return {
            **os.environ,
            "PYTHONPATH": str(settings.pipeline_dir),
            "PYTHONUNBUFFERED": "1",
            "FORCE_COLOR": "0",
            "PYTHON_COLORS": "0",
            "STUDIO_REPO_ROOT": str(self.repo_root or self.source_assets),
            "APOLLO_LIBRARY": str(self.library),
        }


def _marker(folder: Path) -> dict:
    """The folder's project.json if it is Apollo's, else {}."""
    try:
        data = json.loads((folder / HOME / "project.json").read_text("utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) and data.get("schema") == SCHEMA else {}


def is_project(folder: Path) -> bool:
    return bool(_marker(folder))


def _existing(path: str) -> Path:
    folder = Path(path.strip()).expanduser()
    if not path.strip() or not folder.is_absolute() or not folder.is_dir():
        raise ProjectError("Choose an existing folder (absolute path)")
    return folder.resolve()


def _prepare(folder: Path) -> None:
    """Make `<folder>/apollo/`. Refuses an `apollo` folder that holds something else."""
    home = folder / HOME
    if not is_project(folder):
        if home.exists() and (not home.is_dir() or any(home.iterdir())):
            raise ProjectError(f"{home} already exists and isn't an Apollo project")
        marker = {
            "schema": SCHEMA,
            "name": folder.name,
            "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        }
        home.mkdir(exist_ok=True)
        (home / ".gdignore").touch()
        (home / "project.json").write_text(json.dumps(marker, indent=2) + "\n", "utf-8")
    (home / "assets").mkdir(exist_ok=True)


def _key(folder: Path) -> str:
    """A short, readable id that stays the same for the same folder."""
    stem = re.sub(r"[^a-z0-9]+", "-", folder.name.lower()).strip("-")[:40] or "project"
    return f"{stem}-{hashlib.sha256(str(folder).encode()).hexdigest()[:8]}"


def browse(path: str | None) -> dict:
    """The folders inside one, for the Open folder dialog. Hidden ones are left out."""
    folder = _existing(path) if path else Path.home().resolve()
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


def assets_dir(project: Project) -> str | None:
    """Where published assets go in an open folder, written down the first time. None otherwise."""
    if not project.folder or not is_project(project.folder):
        return None
    if not _marker(project.folder).get("assets_dir"):
        set_assets_dir(project)
    return str(_marker(project.folder)["assets_dir"])


def set_assets_dir(project: Project, value: str | None = None) -> None:
    """Choose it, or with no value write down the default for this kind of game."""
    # The pipeline does the publishing, so it owns the rules. It imports Project: import late.
    from prometheus.studio.pipeline import run_json

    if not project.folder:
        raise ProjectError("Open a folder first")
    run_json(project, "asset", "assets-dir", *([] if value is None else [f"--set={value}"]))


def _is_asset(folder: Path) -> bool:
    try:
        record = json.loads((folder / "asset.json").read_text("utf-8"))
        return str(record["schema"]).startswith("apollo.asset/")
    except (OSError, ValueError, KeyError, TypeError):
        return False


def _find_assets(origin: Path, library: Path) -> list[Path]:
    """Every asset folder in `origin`. Hidden folders and the project's own library are left out,
    a linked folder is taken only if it is an asset itself, and an asset is not searched inside."""
    if _is_asset(origin):
        return [origin]
    found = []
    for root, folders, _ in os.walk(origin):
        deeper = []
        for name in sorted(folders):
            folder = Path(root) / name
            if name.startswith(".") or folder == library:
                continue
            if _is_asset(folder):
                found.append(folder)
            else:
                deeper.append(name)
        folders[:] = deeper  # os.walk does not follow links
    return sorted(found)


def import_assets(project: Project, source: str) -> dict:
    """Copy the assets in a folder, at any depth, into the project. The originals stay put."""
    origin = _existing(source)
    if not project.folder:
        raise ProjectError("Open a folder first")
    copied, skipped = [], []
    for asset in _find_assets(origin, project.library.resolve()):
        target = project.library / asset.name
        if target.exists():
            skipped.append(asset.name)
            continue
        # Copied aside first: a half-copied asset must never show up in the library.
        partial = project.library / f".{asset.name}.part"
        shutil.rmtree(partial, ignore_errors=True)
        try:
            shutil.copytree(asset, partial)
            partial.rename(target)
        except OSError as exc:
            shutil.rmtree(partial, ignore_errors=True)
            raise ProjectError(f"Couldn't copy {asset.name}: {exc}") from exc
        copied.append(asset.name)
    if not copied and not skipped:
        raise ProjectError(f"No assets in {origin}")
    return {"copied": copied, "skipped": skipped}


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
        # APOLLO_LIBRARY wins for the default project, as it does on the command line.
        if name == DEFAULT and not library:
            library = os.environ.get("APOLLO_LIBRARY")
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
        """Open a folder as a project, making `<folder>/apollo/` the first time."""
        folder = _existing(path)
        # Picking a project's own apollo folder means the project.
        if folder.name == HOME and is_project(folder.parent):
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
