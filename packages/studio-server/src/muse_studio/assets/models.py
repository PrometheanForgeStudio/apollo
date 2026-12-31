"""Model files in the project folder that could become assets."""

import os
from pathlib import Path

from hephaestus_server.library_format import MODEL_FILES
from hephaestus_server.process import run_json
from muse_studio.assets.ids import SLOW
from muse_studio.host import host
from muse_studio.projects import Project


def project_models(project: Project) -> list[dict]:
    """Model files already in the project folder, outside the app's own, and the ones saved to
    `incoming` in the app's folder (work from an open Blender on its way in)."""
    if not project.folder:
        return []
    root, found = project.folder.resolve(), []
    home = host().home
    for base in (root / home / "incoming", root):
        for folder, names, files in os.walk(base):
            names[:] = [
                n for n in names if n not in (home, "node_modules") and not n.startswith(".")
            ]
            for name in files:
                path = Path(folder) / name
                if path.suffix.lower() in MODEL_FILES and path.resolve().is_relative_to(root):
                    found.append(
                        {"path": path.relative_to(root).as_posix(), "bytes": path.stat().st_size}
                    )
            if len(found) >= 200:
                break
    return sorted(found, key=lambda f: f["path"])[:200]


def _project_model(project: Project, path: str) -> Path:
    if path not in {m["path"] for m in project_models(project)}:
        raise ValueError(f"{path} is not a model in this project")
    return project.folder / path


def inspect_project_model(project: Project, path: str) -> dict:
    return run_json(project, "asset", "inspect", str(_project_model(project, path)), timeout=SLOW)
