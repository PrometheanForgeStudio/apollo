"""Ports and settings that several node types have in common."""

from __future__ import annotations

from hephaestus.values import NUMBERED  # noqa: F401  (the node modules take it from here)

IMPORT = {"path": str, "licence": str, "licence_note": str}
SEEDED = {"seed": int, "seed_offset": int}
RIGGED = {"mesh": ("mesh", "mesh"), "report": ("report", "report")}
