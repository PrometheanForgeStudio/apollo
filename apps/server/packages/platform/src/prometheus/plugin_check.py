"""`check-plugin`: holds a plugin's folder to docs/PLUGIN_STANDARD.md, then loads it into an app
of its own, as the app would."""

from __future__ import annotations

import os
import re
import shutil
import tempfile
from collections.abc import Sequence
from pathlib import Path

from prometheus import plugins

FILES = ("AGENTS.md", "CLAUDE.md", "README.md", "CHANGELOG.md", "LICENSE")
LEFT_OUT = ("__pycache__", "node_modules", ".git", ".venv")


def layout(folder: Path) -> list[str]:
    """What is not as the standard has it. Raises `PluginError` for a manifest nobody takes."""
    manifest = plugins.read_manifest(folder)
    found = [f"There is no {name}" for name in FILES if not (folder / name).is_file()]
    found += [
        f"{plugins.MANIFEST}: {key} is empty"
        for key in ("description", "licence")
        if not getattr(manifest, key)
    ]
    changelog = folder / "CHANGELOG.md"
    heading = rf"^## .*(?<![\d.]){re.escape(manifest.version)}(?![\d.])"
    if changelog.is_file() and not re.search(
        heading, changelog.read_text(encoding="utf-8"), re.MULTILINE
    ):
        found.append(f"CHANGELOG.md has no heading for {manifest.version}")

    found += [
        f"{child.name}/ is a Python package at the root: it belongs in server/"
        for child in sorted(folder.iterdir())
        if child.name not in ("server", "tests") and (child / "__init__.py").is_file()
    ]
    if server := manifest.server:
        core = manifest.name.replace("-", "_")
        if server.package != f"{core}_server":
            found.append(f"server.package is {server.package}, not {core}_server")
        for package in (server.package, *server.imports):
            if package != core and not package.startswith(f"{core}_"):
                found.append(f"{package}: a package's name starts with {core}")
            if not (folder / "server" / package / "__init__.py").is_file():
                found.append(f"{package} is not in server/")
    if web := manifest.web:
        found += [
            f"{path} is not in web/dist/"
            for path in (web.script, web.style)
            if path and not path.startswith("web/dist/")
        ]
        if not any((folder / "web/src").glob("index.*")):
            found.append("There is no web/src/index.tsx")
    return found


def load(folders: Sequence[Path]) -> list[str]:
    """Why an app with these plugins would not run them all. The ones needed come first."""
    from fastapi.testclient import TestClient

    from prometheus.config import Settings
    from prometheus.main import create_app

    with tempfile.TemporaryDirectory() as made:
        work = Path(made).resolve()
        copies = []
        for number, folder in enumerate(folders):
            copies.append(work / str(number))
            # As a clone would have it: what is built or fetched beside the code is no part of it.
            shutil.copytree(folder, copies[-1], ignore=shutil.ignore_patterns(*LEFT_OUT))
        settings = Settings(
            data_dir=work / "data",
            dev_plugins=os.pathsep.join(map(str, copies)),
            bundled_plugins=False,
        )
        app = create_app(settings)
        with TestClient(app):
            errors = app.state.plugin_host.errors()
        app.state.db.engine.dispose()
        return errors
