"""Every built-in pipeline, by id."""

from __future__ import annotations

# Audio and the surfaces have files of their own.
from tools.core.audio_pipelines import MUSIC, SFX
from tools.core.pipeline import Pipeline
from tools.core.pipelines.builtin.animate_3d import ANIMATE_3D
from tools.core.pipelines.builtin.change_3d import CHANGE_3D, CREATE_3D
from tools.core.pipelines.builtin.character_3d import CHARACTER_3D
from tools.core.pipelines.builtin.copy_3d import COPY_3D
from tools.core.pipelines.builtin.finishes_3d import FINISHES_3D
from tools.core.pipelines.builtin.market_3d import MARKET_3D
from tools.core.pipelines.builtin.prop_3d import PROP_3D
from tools.core.pipelines.builtin.prop_3d_from_brief import PROP_3D_FROM_BRIEF
from tools.core.pipelines.builtin.prop_sheet_3d import PROP_SHEET_3D
from tools.core.pipelines.builtin.sprite_2d import SPRITE_2D
from tools.core.surface_pipelines import TEXTURE_PBR, TILESET_2D

PIPELINES: dict[str, Pipeline] = {
    p.id: p
    for p in (
        PROP_3D,
        PROP_3D_FROM_BRIEF,
        PROP_SHEET_3D,
        CHARACTER_3D,
        SPRITE_2D,
        TILESET_2D,
        TEXTURE_PBR,
        MUSIC,
        SFX,
        ANIMATE_3D,
        CHANGE_3D,
        CREATE_3D,
        COPY_3D,
        FINISHES_3D,
        MARKET_3D,
    )
}


def get(pipeline_id: str) -> Pipeline:
    try:
        return PIPELINES[pipeline_id]
    except KeyError:
        raise KeyError(f"no pipeline {pipeline_id!r}; known: {', '.join(PIPELINES)}") from None
