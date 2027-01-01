"""Blender MCP on the Downloads tab."""

from __future__ import annotations

from hephaestus.components.model import Component, Recipe, setup_module
from muse.models.blender_mcp import install as blender_mcp_setup


def blender_mcp() -> Component:
    found = blender_mcp_setup.status()["installed"]
    return Component("blender-mcp", "Blender MCP (Blender Lab)", "tool",
                     "for skills that work in your open Blender; agents run its code without asking you",
                     "GPL-3.0-or-later", "https://projects.blender.org/lab/blender_mcp", 0.1, found,
                     str(blender_mcp_setup.folder()), None, ["git", "uv", "blender"], "" if found else "not downloaded",
                     installable=not found, removable=found,
                     hint="Needs Blender 5.1 or newer. Offered to agents only while a skill that needs it is on.")


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((1225, blender_mcp),)
RECIPES = {"blender-mcp": Recipe(setup_module("blender_mcp"), lambda c, folder: blender_mcp_setup.remove())}
