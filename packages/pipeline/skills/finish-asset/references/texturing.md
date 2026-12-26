# Texturing

Adapted from blender-kiln.

## Choose
| Need | Way |
|---|---|
| Stylised, low poly | plain material values, no images |
| Realistic wood, metal, stone, fabric | a Poly Haven scan |
| One markedly different zone | a second material on those faces |

## Script with a Poly Haven set
Pass `textures=["<id>:1k"]` to `create_model` or `change_model`, with an id from
`search_polyhaven`. There is no separate download tool. In the script, `TEXTURES["<id>"]` is a
dictionary of map name to local path. Map names come from Poly Haven and differ a little between
assets, so print them. Use the OpenGL normal map (`nor_gl`), not `nor_dx`. (For a `models`
asset, `TEXTURES["<id>"]["gltf"]` is a file to import with `bpy.ops.import_scene.gltf`.)
```python
maps = {name.lower(): path for name, path in TEXTURES["<id>"].items()}
print("maps", sorted(maps))
COLOR = maps.get("diffuse") or maps["col_1"]
ROUGH, NORMAL = maps["rough"], maps["nor_gl"]
TILE = 1.0   # how many times the texture repeats

mat = bpy.data.materials.new("M_Wood_Scanned")
mat.use_nodes = True
nt = mat.node_tree
bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
coords = nt.nodes.new("ShaderNodeUVMap")
mapping = nt.nodes.new("ShaderNodeMapping")
mapping.inputs["Scale"].default_value = (TILE, TILE, 1)
nt.links.new(coords.outputs["UV"], mapping.inputs["Vector"])

def image(path, data):
    node = nt.nodes.new("ShaderNodeTexImage")
    node.image = bpy.data.images.load(path)
    if data:
        node.image.colorspace_settings.name = "Non-Color"
    nt.links.new(mapping.outputs["Vector"], node.inputs["Vector"])
    return node.outputs["Color"]

nt.links.new(image(COLOR, False), bsdf.inputs["Base Color"])
nt.links.new(image(ROUGH, True), bsdf.inputs["Roughness"])
normal = nt.nodes.new("ShaderNodeNormalMap")
nt.links.new(image(NORMAL, True), normal.inputs["Color"])
nt.links.new(normal.outputs["Normal"], bsdf.inputs["Normal"])

for o in common.mesh_objects():   # narrow this to the parts that are this material
    common.ensure_uvs(o)
    o.data.materials.clear()
    o.data.materials.append(mat)
```
If the model has several materials, do not clear them: replace only the slot you mean.

## Notes
- Box projection and generated coordinates do not export. Map through UVs.
- UVs from a smart project cut grain in random directions. Check the render.
- Then `check_model(..., "uv")` and `view_model`.
