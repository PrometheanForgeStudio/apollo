"""Who this app is. A new app edits app.json, which the web UI reads too."""

from __future__ import annotations

import json
from dataclasses import dataclass
from importlib.resources import files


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

    @property
    def env_prefix(self) -> str:
        return f"{self.slug.upper().replace('-', '_')}_"


APP = AppIdentity(**json.loads(files("prometheus").joinpath("app.json").read_text("utf-8")))
