# Working in Blender (Blender MCP)

This is how you make and change models: there is no other way for an agent. It needs Blender MCP
tools in your own session. If you have none, say so and give the person the setup below.

**Blender not open?** When your Blender tools get no answer, call Apollo's `open_blender`: it starts
Blender with the server running. It needs the add-on installed and a computer with a screen.

**What is different.** Code you send with `execute_blender_code` runs at once in their Blender.
Apollo asks for no approval, keeps no script and makes no version until you bring the result back.
So: work only on what was asked, never delete or clear what you did not make, never open, save over
or quit their file, and touch no files outside the project folder. Say what you are about to change
before the first call that changes it.

## Set up

Apollo's Models & tools page installs it ("Blender MCP (Blender Lab)"): the Blender Foundation's
server, at a pinned version, and its add-on. The assistant and the agents Apollo runs are given it
by Apollo; there is nothing to configure, and its tools appear as `blender_*` or
`mcp__blender__*`. An agent started outside Apollo needs it in its own settings:

```json
{"mcpServers": {"blender": {"command": "/home/NAME/apollo/engines/blender-mcp/venv/bin/blender-mcp"}}}
```

(The path on their computer is on the Models & tools page; Windows: `venv\\Scripts\\blender-mcp.exe`.)

## Setup code

`open_blender()` first, even when Blender is already open: it returns `helpers`, the folder of
Apollo's Blender helpers. Then, once, and again if names are missing:

```python
import sys, bpy, bmesh, mathutils
sys.path.append("HELPERS")          # the folder open_blender gave
import common
scene = bpy.data.scenes.get("Apollo ASSET_ID") or bpy.data.scenes.new("Apollo ASSET_ID")
bpy.context.window.scene = scene    # their own scenes are left alone
```

To change a version: `export_model(asset_id, version, "glb")` gives a `path`; import it into the
empty scene with `bpy.ops.import_scene.gltf(filepath=PATH)`, then `common.drop_bone_shapes()`.
To build a new model the scene stays empty. `common.live()` does nothing here: they can see it.
Snippets in Apollo's skills assume this setup.

## The tools (Blender Lab MCP 1.0.3)

| Tool | Use |
|---|---|
| `get_objects_summary` | The scene: first call, and before each step |
| `get_object_detail_summary(name)` | One object's transforms, modifiers, materials |
| `execute_blender_code(code)` | Build, clean, export. To get data back, set `result` to a dict |
| `jump_to_view3d_object_by_name(name)` | Frame the model before looking |
| `get_screenshot_of_area_as_image("VIEW_3D")` | Look, after each step that changed shape or material |
| `render_viewport_to_path` | A picture written to a file |
| `search_api_docs`, `get_python_api_docs`, `search_manual_docs` | Look an API up instead of recalling it |

Look at least four times in a build, and from a second side after texturing. Frame first: the
screenshot shows the viewport as it is aimed.

## Poly Haven

There is no marketplace tool here. `search_polyhaven` gives ids; fetch one with Apollo's own code
(stdlib only, CC0), then record it with `log_asset`:

```python
from pathlib import Path
import sys, tempfile
sys.path.append(str(Path("HELPERS").parents[2]))
from tools.core import polyhaven
got = polyhaven.fetch("ID", "1k", Path(tempfile.mkdtemp()))
TEXTURES = {"ID": {name: str(path) for name, path in got["paths"].items()}}
result = {"maps": sorted(TEXTURES["ID"])}
```

A model comes the same way: `bpy.ops.import_scene.gltf(filepath=TEXTURES["ID"]["gltf"])`. Sketchfab
and Poly Pizza models: `search_market` and `get_market_model`.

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
