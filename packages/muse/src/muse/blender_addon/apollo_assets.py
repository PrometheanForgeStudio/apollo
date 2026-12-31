"""Apollo inside Blender: the models of a game project, imported from its `apollo/assets` folder.

Install it in Blender with Preferences › Add-ons › Install from Disk, then open the 3D view's
sidebar (N) and its Apollo tab. It only reads the project: nothing is written there, and no
server has to run.
"""

from __future__ import annotations

import json
from pathlib import Path

bl_info = {"name": "Apollo assets", "author": "Apollo", "version": (1, 0, 0), "blender": (4, 2, 0),
           "location": "View3D > Sidebar > Apollo", "category": "Import-Export",
           "description": "Import the models of an Apollo game project"}


def _read(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def model_of(folder: Path) -> Path | None:
    """The model of an asset's standard version, else of its newest one that has a model."""
    asset = _read(folder / "asset.json")
    order = [asset.get("approved"), *reversed(asset.get("versions") or [])]
    for version in filter(None, order):
        record = _read(folder / version / "version.json")
        made = record.get("artifacts") or {}
        main = made.get(record.get("main_artifact"))
        meshes = [a for a in (main, *reversed(list(made.values())))
                  if a and str(a.get("kind", "")) == "mesh.glb"]
        for mesh in meshes:
            path = (folder / version / mesh.get("path", "")).resolve()
            # a record names files inside its own version only
            if path.is_file() and path.is_relative_to((folder / version).resolve()):
                return path
    return None


def models(project: Path) -> list[tuple[str, str, Path]]:
    """(id, name, model file) of each asset of a game folder that has a model, by name."""
    root = project / "apollo" / "assets"
    found = []
    for folder in root.iterdir() if root.is_dir() else ():
        if path := model_of(folder):
            found.append((folder.name, str(_read(folder / "asset.json").get("name") or folder.name), path))
    return sorted(found, key=lambda m: m[1].lower())


try:
    import bpy
except ImportError:  # read by tests, outside Blender
    bpy = None

if bpy:

    class APOLLO_OT_import(bpy.types.Operator):
        bl_idname = "apollo.import_asset"
        bl_label = "Import from Apollo"
        bl_options = {"REGISTER", "UNDO"}

        path: bpy.props.StringProperty()

        def execute(self, context):
            if "FINISHED" not in bpy.ops.import_scene.gltf(filepath=self.path):
                return {"CANCELLED"}
            return {"FINISHED"}

    class APOLLO_PT_assets(bpy.types.Panel):
        bl_label = "Apollo"
        bl_space_type = "VIEW_3D"
        bl_region_type = "UI"
        bl_category = "Apollo"

        def draw(self, context):
            layout = self.layout
            layout.prop(context.scene, "apollo_project", text="Game")
            layout.prop(context.scene, "apollo_filter", text="", icon="VIEWZOOM")
            project = context.scene.apollo_project
            if not project:
                layout.label(text="Choose the game's folder")
                return
            wanted = context.scene.apollo_filter.lower()
            found = [m for m in models(Path(bpy.path.abspath(project))) if wanted in m[1].lower()]
            if not found:
                layout.label(text="No models found")
            for _, name, path in found[:50]:
                layout.operator(APOLLO_OT_import.bl_idname, text=name, icon="IMPORT").path = str(path)

    _CLASSES = (APOLLO_OT_import, APOLLO_PT_assets)

    def register():
        for cls in _CLASSES:
            bpy.utils.register_class(cls)
        bpy.types.Scene.apollo_project = bpy.props.StringProperty(subtype="DIR_PATH")
        bpy.types.Scene.apollo_filter = bpy.props.StringProperty(options={"TEXTEDIT_UPDATE"})

    def unregister():
        del bpy.types.Scene.apollo_project, bpy.types.Scene.apollo_filter
        for cls in reversed(_CLASSES):
            bpy.utils.unregister_class(cls)
