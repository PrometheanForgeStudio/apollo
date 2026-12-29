"""Model files in the project folder that could become assets."""

import os
from pathlib import Path

from prometheus.studio.assets.ids import SLOW
from prometheus.studio.pipeline import run_json
from prometheus.studio.projects import Project

MODEL_FILES = (".glb", ".gltf", ".fbx", ".obj", ".stl", ".blend")
"""The same as `tools.core.providers.importer.MODELS`."""


def project_models(project: Project) -> list[dict]:
    """Model files already in the project folder, outside Apollo's own, and the ones saved to
    apollo/incoming (work from an open Blender on its way in)."""
    if not project.folder:
        return []
    root, found = project.folder.resolve(), []
    for base in (root / "apollo" / "incoming", root):
        for folder, names, files in os.walk(base):
            names[:] = [
                n for n in names if n not in ("apollo", "node_modules") and not n.startswith(".")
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
