"""A model from a picture, for sheets and characters."""

from __future__ import annotations

from tools.core.pipeline import Stage
from tools.core.pipelines.builtin.prop_3d import prop3d_stages


def made_from_picture(p: dict) -> tuple[list[Stage], str]:
    """The stages up to a fresh mesh from a picture, and the "<stage>:<artifact>" of that mesh."""
    stages = prop3d_stages({**p, "source": "image"})
    last = max(i for i, s in enumerate(stages) if s.id in ("source", "pixel-match"))
    return stages[: last + 1], f"{stages[last].id}:mesh"
