"""The game projects Apollo works for, and the folders each one uses."""

import json
import os
import re
import threading
from dataclasses import dataclass
from pathlib import Path

from prometheus.studio.env import pipeline_settings

NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
DEFAULT = "default"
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
    """The game repository. None until someone names one: the asset library works without."""
    library_override: Path | None = None

    @property
    def source_assets(self) -> Path:
        value = Path(_pipeline_paths().get("source_assets") or "~/apollo/source-assets")
        value = value.expanduser()
        if not value.is_absolute():
            value = (self.repo_root or Path.home()) / value
        return value

    @property
    def library(self) -> Path:
        return self.library_override or self.source_assets / "library"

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
        data = self._read()
        return data["active"], [self._project(n, e) for n, e in data["projects"].items()]

    def get(self, name: str) -> Project:
        entry = self._read()["projects"].get(name)
        if entry is None:
            raise ProjectError(f"No project called {name}")
        return self._project(name, entry)

    def active(self) -> Project:
        return self.get(self._read()["active"])

    def save(self, name: str, repo_root: str, library: str | None = None) -> Project:
        if not NAME.match(name):
            raise ProjectError("Use lowercase letters, numbers, dashes and underscores")
        root = Path(repo_root.strip()).expanduser()
        if not repo_root.strip() or not root.is_absolute() or not root.is_dir():
            raise ProjectError("The game repository has to be an existing folder (absolute path)")
        if library and not Path(library).expanduser().is_absolute():
            raise ProjectError("The library folder has to be an absolute path")
        with _lock:
            data = self._read()
            data["projects"][name] = {"repo_root": str(root.resolve()), "library": library or None}
            self._write(data)
        return self.get(name)

    def activate(self, name: str) -> None:
        with _lock:
            data = self._read()
            if name not in data["projects"]:
                raise ProjectError(f"No project called {name}")
            data["active"] = name
            self._write(data)

    def remove(self, name: str) -> None:
        """Forget a project. Its files are not touched."""
        if name == DEFAULT:
            raise ProjectError("The default project can't be removed")
        with _lock:
            data = self._read()
            data["projects"].pop(name, None)
            self._write(data)
