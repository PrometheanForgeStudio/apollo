"""The Godot program: where it is and its licence. Used to draw SVGs, and by the game provider."""

from __future__ import annotations

from tools.core import locate
from tools.core.licensing import LicenceRecord

GODOT_LICENCE = LicenceRecord(
    "Godot Engine", "not-applicable", code_licence="MIT",
    output_terms="Godot claims no rights over your content", source_url="https://godotengine.org/license/",
    verified_on="2026-12-18")


def godot_exe() -> str | None:
    return locate.find("godot", env_var="APOLLO_GODOT", aliases=("godot4",))
