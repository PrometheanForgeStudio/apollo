"""Import one mesh into an Unreal project and report what arrived.

Runs inside Unreal's own Python (`-run=pythonscript`), so it imports `unreal`; the provider
puts MESH and REPORT above this text before it hands it over.
"""

import json

import unreal  # noqa: F401  (only exists inside the editor)

FOLDER = "/Game/ApolloCheck"

report = {"meshes": 0, "skeletons": 0, "materials": 0, "animations": 0, "errors": [], "warnings": []}
try:
    task = unreal.AssetImportTask()
    task.filename = MESH  # noqa: F821
    task.destination_path = FOLDER
    task.automated = True
    task.save = False
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    for path in unreal.EditorAssetLibrary.list_assets(FOLDER, recursive=True):
        found = unreal.EditorAssetLibrary.load_asset(path)
        if isinstance(found, (unreal.StaticMesh, unreal.SkeletalMesh)):
            report["meshes"] += 1
        elif isinstance(found, unreal.Skeleton):
            report["skeletons"] += 1
        elif isinstance(found, unreal.MaterialInterface):
            report["materials"] += 1
        elif isinstance(found, unreal.AnimSequence):
            report["animations"] += 1
    if not report["meshes"]:
        report["errors"].append("Unreal imported no mesh: see the log")
except Exception as error:  # the report is how the caller hears of it
    report["errors"].append(str(error))
with open(REPORT, "w", encoding="utf-8") as out:  # noqa: F821
    json.dump(report, out)
