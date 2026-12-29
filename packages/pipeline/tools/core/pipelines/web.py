"""Compressed copies for the web."""

from __future__ import annotations

from tools.core.pipeline import Stage


def web_stage(meshes: dict) -> Stage:
    return Stage(
        "web",
        capability="mesh.compress",
        provider="gltfpack",
        title="Compressed copies for the web",
        inputs=meshes,
        timeout_s=900,
    )


def web_copy(stages: list[Stage]) -> dict[str, str]:
    """What the package step takes of a character's web copy."""
    return {"web": "web:mesh"} if any(s.id == "web" for s in stages) else {}
