"""Who this app is. A new app edits app.json, which the web UI reads too."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import prometheus


@dataclass(frozen=True)
class AppIdentity:
    name: str
    """Shown to people."""
    slug: str
    """Names the data folder, database, cookie and environment variables."""
    description: str
    repo: str
    """GitHub "owner/name", for the help link and update checks."""
    features: list[str]
    """The optional features that are on (see prometheus.features)."""
    plugins: list[dict[str, str]] = field(default_factory=list)
    """The plugins it ships with: `{address, ref, hash}` (see prometheus.plugins.bundled)."""
    catalog: list[dict] = field(default_factory=list)
    """What the app suggests in its catalogs: `{kind, address, ref, name, title, off}`. Nothing
    of it is fetched until a person asks."""

    @property
    def env_prefix(self) -> str:
        return f"{self.slug.upper().replace('-', '_')}_"


APP_DIR = next(d for d in map(Path, prometheus.__path__) if (d / "app.json").is_file())
"""The app's own `prometheus` folder: app.json, its tables and migrations, and the built web UI."""

APP = AppIdentity(**json.loads((APP_DIR / "app.json").read_text("utf-8")))
