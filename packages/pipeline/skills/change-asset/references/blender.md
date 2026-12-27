# Working in Blender (build scripts)

This is how you make and change models: there is no other way for an agent. `run_build_script` runs
your Python in a background Blender on Apollo's computer. Blender does not need to be open.

**What is different.** The script runs at once, with no approval and no sandbox, and makes no
version until you bring the result back. So: work only on what was asked, and touch no files outside
the project folder and Blender's temporary folder. Say what you are about to change before the first
run that changes it.

## Scripts

`run_build_script(asset_id, name, code, start, look)` keeps each script, numbered, in the model's
own folder (`<library>/<asset-id>/scripts/`), so the person can read how the model was built.

- One step each ("seat", "legs", "materials", "export"), named for what it does.
- Each run is a new Blender that opens the model as the last run left it. Objects and materials
  stay; variables do not. Find things by their names.
- `bpy`, `bmesh`, `mathutils` and `common` are imported. Import anything else you use.
- Put what you want back in `result`, or `print` it.
- A script that fails changes nothing and is kept as `.failed.py`: fix it and run it again.
- A new model needs its asset first: `create_asset`.
- Never write these scripts into Apollo's own folder or into the game's repository.

To change a version, give `start="v0002"` on the first run: the script starts with that version's
model in an empty scene. `start="new"` begins again from nothing. Leave `start` out after that.
`common.live()` does nothing here. Snippets in Apollo's skills are code for these scripts.

## Looking

Each run returns pictures of the whole model, colour then grey (not the underside). Look at them
after every step that changed shape or material. For the underside, close-ups or animation, import
the result and use `view_model`. To check an API name, print what exists (`print(dir(x))`).

## Poly Haven

There is no marketplace tool here. `search_polyhaven` gives ids; fetch one with Apollo's own code
(stdlib only, CC0), then record it with `log_asset`:

```python
from pathlib import Path
import tempfile
from tools.core import polyhaven
got = polyhaven.fetch("ID", "1k", Path(tempfile.mkdtemp()))
result = {name: str(path) for name, path in got["paths"].items()}
```

A later script needs the paths again: take them from this one's `result` and write them in. A model
comes the same way: `bpy.ops.import_scene.gltf(filepath=PATH)` on its `gltf` entry, then record it
with `log_asset`. Sketchfab and Poly Pizza models: `search_market` and `get_market_model`.

## Bringing the work back

A change is not done until Apollo has it.

1. Export a GLB into the project folder (`studio_project` gives it), under `apollo/incoming/`, with
   a new name each time:

   ```python
   rigged = any(o.type == "ARMATURE" for o in bpy.context.scene.objects)
   bpy.ops.export_scene.gltf(filepath="/path/to/project/apollo/incoming/name-01.glb",
                             export_format="GLB", export_yup=True, use_active_scene=True,
                             export_apply=not rigged)
   ```

2. `list_project_models`, then `import_project_model(path, name, asset_id=..., version=..., note_ids=[...])`: a new version of
   that asset. `version` is the one you started from (its licences and finishes are kept). Without
   `asset_id` it is a new asset.
3. Check it as any version: `view_model`, `inspect_model`, `check_model`.
