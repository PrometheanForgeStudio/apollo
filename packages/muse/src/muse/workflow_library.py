"""The library of template workflows: ready graphs to copy into a project and change.

Most are written by `workflow.export` from a built-in pipeline and a set of its parameters, so each
builds what that pipeline builds; the app's profile adds graphs written as they are. A parameter named in `asked` needs a value before the pipeline can
be written at all: it is exported with a stand-in, and the input it lands in is asked for at every
run.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Callable

from muse.workflow import writing
from hephaestus import app_plugins
from hephaestus import profile, workflow
from muse import quality
from muse.pipelines import REDUCES, get


@dataclass(frozen=True)
class Template:
    id: str
    pipeline: str
    category: str
    title: str
    description: str
    params: dict = field(default_factory=dict)     # what is written into the graph
    asked: dict = field(default_factory=dict)      # parameter -> (stand-in, the input it becomes)
    # Written as it is, or made by a function, instead of from a pipeline.
    graph: dict | Callable[[], dict] | None = None


def _asked(**params: str) -> dict:
    return {name: (stand_in, name) for name, stand_in in params.items()}


_PROMPT = {"prompt": ("-", "prompt")}
_PICTURE = {"image": ("picture.png", "path")}
_MODEL = {"path": ("model.glb", "path")}
_VERSION = {"change_version": ("v0001", "version")}

TEMPLATES = {t.id: t for t in (
    Template("prop-3d", "prop-3d", "prop", "Prop from a built-in shape",
             "Make a simple shape in Blender, clean it up, check it and package it."),
    Template("prop-3d-from-brief", "prop-3d-from-brief", "prop", "Prop from a description",
             "Draw a concept, cut it out, draw the other sides and make the mesh.", asked=_PROMPT),
    Template("prop-3d-picture", "prop-3d", "prop", "Prop from a picture",
             "Make a mesh from your picture, then clean it up and package it.",
             {"source": "image"}, _PICTURE),
    Template("prop-3d-model", "prop-3d", "prop", "Clean up a model",
             "Bring a model file, clean it up for a game engine, check it and package it.",
             {"source": "import"}, _MODEL),
    Template("prop-3d-kiln", "prop-3d", "prop", "Prop from Kiln", "Make a prop from a Kiln template.",
             {"source": "kiln"}),
    Template("prop-sheet-3d", "prop-sheet-3d", "prop", "Prop sheet from a picture",
             "Several props from one picture, split, cleaned and packaged together.", asked=_PICTURE),
    Template("prop-sheet-model", "prop-sheet-3d", "prop", "Prop sheet from a model",
             "Split a model of several props, clean each one and package them together.",
             {"source": "import"}, _MODEL),
    Template("create-3d", "create-3d", "prop", "Model from a script",
             "Build a model with a Blender script that you read and approve.",
             asked={"script": ("pass", "script")}),
    Template("copy-3d", "copy-3d", "prop", "Bring in a model", "Package a model file as it is.",
             asked=_MODEL),
    Template("market-3d", "market-3d", "prop", "Model from a marketplace",
             "Download a model after you have seen who made it and its licence.",
             {"source": "sketchfab"}, {"model_id": ("model", "model_id")}),
    Template("character-3d", "character-3d", "character", "Character from a model",
             "Clean up a character model, rig it and package it.", asked=_MODEL),
    Template("character-3d-picture", "character-3d", "character", "Character from a picture",
             "Make a character's mesh from your picture, rig it and package it.",
             {"source": "image"}, _PICTURE),
    Template("character-3d-quadruped", "character-3d", "character", "Four-legged character from a model",
             "Clean up an animal model, rig it on four legs and package it.", {"body": "quadruped"}, _MODEL),
    # The motions keep a default: the same ones are often wanted again.
    Template("animate-3d", "animate-3d", "character", "Animate a rigged model",
             "Add preset motions to a version that has a rig.", {"motions": "walk,idle"},
             {"from_version": ("v0001", "version")}),
    Template("change-3d", "change-3d", "change", "Change with a script",
             "Change a version with a Blender script that you read and approve.",
             asked={**_VERSION, "script": ("pass", "script")}),
    Template("finishes-3d", "finishes-3d", "change", "Add finishes", "Colour variants inside one model.",
             asked={**_VERSION, "finishes": ("-", "finishes")}),
    Template("sprite-2d", "sprite-2d", "sprite", "Sprite from a description",
             "Draw a picture, cut out its background and pack it.", asked=_PROMPT),
    Template("sprite-2d-pixel", "sprite-2d", "sprite", "Pixel art sprite",
             "Draw a picture and turn it into pixel art.", {"style": "pixel"}, _PROMPT),
    Template("sprite-2d-picture", "sprite-2d", "sprite", "Sprite from a picture",
             "Cut out your picture's background and pack it.", {"source": "import"}, _PICTURE),
    Template("tileset-2d", "tileset-2d", "sprite", "Tileset from a list",
             "Draw square tiles for a 2D map and make a Godot TileSet.", asked=_PROMPT),
    Template("tileset-2d-sheet", "tileset-2d", "sprite", "Tileset from a sheet",
             "Cut your sheet into tiles and make a Godot TileSet.", {"source": "import"}, _PICTURE),
    Template("texture-pbr", "texture-pbr", "texture", "Material from a description",
             "Draw a repeating surface and make its maps.", asked=_PROMPT),
    Template("texture-pbr-picture", "texture-pbr", "texture", "Material from a picture",
             "Make the maps of a surface from your picture.", {"source": "import"}, _PICTURE),
    Template("music", "music", "music", "Music from a description",
             "Make a piece of music, loop it and set its loudness.", asked=_PROMPT),
    Template("music-file", "music", "music", "Prepare a music file",
             "Loop your music on whole bars and set its loudness.", {"source": "import"},
             {"audio": ("music.wav", "path")}),
    Template("sfx", "sfx", "audio", "Synthesised sound effect",
             "Retro and interface sounds from the built-in synthesiser."),
    Template("sfx-prompt", "sfx", "audio", "Sound effect from a description",
             "Make short sounds from a description.", {"source": "prompt"}, _PROMPT),
    Template("sfx-file", "sfx", "audio", "Prepare a sound file",
             "Trim your sound, level it and export it.", {"source": "import"},
             {"audio": ("sound.wav", "path")}),
    *(Template(name, "", category, title, description, graph=graph)
      # A plugin's are named after it, and never take a built-in one's place.
      for name, (category, title, description, graph)
      in {**app_plugins.templates(), **profile.current().templates()}.items()),
)}


def listing() -> list[dict]:
    return [{"id": t.id, "pipeline": t.pipeline, "category": t.category, "title": t.title,
             "description": t.description,
             "needs_version": any(name in ("change_version", "from_version") for name in (*t.params, *t.asked))}
            for t in TEMPLATES.values()]


def build(template_id: str, asset: dict | None = None) -> dict:
    """The template's graph, with the triangle budget of the detail tier of the `asset` it is for.
    Raises ValueError for one there is none of."""
    template = TEMPLATES.get(template_id)
    if template is None:
        raise ValueError(f"no template {template_id[:64]!r}; known: {', '.join(TEMPLATES)}")
    if template.graph:
        data = {"schema": workflow.SCHEMA, "id": template.id, "label": template.title,
                **(template.graph() if callable(template.graph) else copy.deepcopy(template.graph))}
        workflow.compile_workflow(data)
        return data
    params = template.params | {name: stand_in for name, (stand_in, _) in template.asked.items()}
    budget = quality.tier_budget(asset or {})
    if budget and template.pipeline in REDUCES:
        params["max_triangles"] = str(budget)
    data = writing.export(get(template.pipeline), params)
    for _, name in template.asked.values():
        data["inputs"][name].pop("default")
    data.update(id=template.id, label=template.title)
    return data
