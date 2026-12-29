"""Every built-in node type, one module each. A new node is a new module and its line here; the
order is the order an editor lists them in.
"""

from __future__ import annotations

from importlib import import_module

# The node modules use these, which import each other through `pipelines`: it has to come first.
from tools.core import pipelines  # noqa: F401
from tools.core.workflow.node_type import NodeType


_MODULES = (
    "file.picture",
    "file.mesh",
    "image.generate",
    "image.remove_background",
    "mesh.from_image",
    "mesh.paint_from_photo",
    "mesh.procedural",
    "mesh.inspect",
    "mesh.process",
    "mesh.preview",
    "check.prop",
    "engine.export",
    "image.pixelize",
    "image.part",
    "image.place_parts",
    "image.sprites",
    "image.tiles",
    "image.material",
    "version.picture",
    "version.part",
    "preview.picture",
    "godot.load_resource",
    "check.godot_resource",
    "check.tileset",
    "check.material",
    "check.sprites",
    "export.surface",
    "export.sprites",
    "file.audio",
    "audio.music",
    "audio.sfx_preset",
    "audio.sfx",
    "audio.process",
    "check.audio",
    "export.audio",
    "file.mask",
    "image.brush",
    "image.draw_front",
    "image.draw_back",
    "image.draw_side",
    "mesh.from_views",
    "mesh.kiln",
    "mesh.addon",
    "mesh.lod",
    "mesh.compress",
    "mesh.split_props",
    "check.sheet",
    "export.sheet",
    "version.model",
    "version.rig",
    "version.graft_parts",
    "image.head_crop",
    "mesh.graft_head",
    "mesh.turn",
    "mesh.rig",
    "mesh.bind_parts",
    "rig.move_joints",
    "rig.animate",
    "rig.animate_quadruped",
    "rig.animate_text",
    "rig.unity_names",
    "check.character",
    "version.edit",
    "text.script",
    "mesh.change",
    "mesh.build",
    "rig.still_there",
    "mesh.copy",
    "mesh.finishes",
    "check.model",
    "version.spot_base",
    "mesh.fix_spot",
    "version.skin_base",
    "image.recolour",
    "mesh.repaint",
    "mesh.bake_paint",
    "rig.repaint",
    "market.listing",
    "market.download",
    "image.pagan",
    "image.pad_atlas",
    "image.report",
    "audio.segan",
    "utility.reroute",
    "utility.note",
)


NODE_TYPES: dict[str, NodeType] = {}
for _name in _MODULES:
    _module = import_module(f"{__name__}.{_name}")
    NODE_TYPES[_module.TYPE] = _module.NODE
