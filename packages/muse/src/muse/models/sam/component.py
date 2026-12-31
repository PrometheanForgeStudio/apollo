"""SAM 2.1 on the Downloads tab."""

from __future__ import annotations


from hephaestus.components.model import Component
from muse.components import hub
from muse.models.sam import segment


SAM2 = (segment.REPO, segment.REVISION, segment.FILES)


def sam2() -> Component:
    repo, revision, _ = SAM2
    return hub.row("sam2", "SAM 2.1 large", "finds where each animation part sits on a 2D picture", repo, revision, 0.9,
                   "Apache-2.0", "model.safetensors")


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((520, sam2),)
RECIPES = {"sam2": hub.download(*SAM2)}
