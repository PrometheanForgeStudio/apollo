"""The camera angle LoRA on the Downloads tab."""

from __future__ import annotations


from hephaestus.components.model import Component
from muse.components import hub
from muse.models.camera_views import provider as camera_views


VIEWS = (camera_views.REPO, camera_views.REVISION, [camera_views.LORA, "README.md"])


def views() -> Component:
    repo, revision, _ = VIEWS
    return hub.row("camera-views", "Camera angles (sprite-sheet LoRA)", "draws an object from four angles", repo, revision,
                   0.08, "Apache-2.0", camera_views.LORA, ("flux2-klein",))


# (place on the Downloads tab, what makes the row or rows)
ROWS = ((540, views),)
RECIPES = {"camera-views": hub.download(*VIEWS)}
