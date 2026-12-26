# Texturing

Adapted from blender-kiln. Skip it when the model already has good textures or materials. A model
with materials: ask whether to re-texture or add.

## Choose
| Need | Way |
|---|---|
| Stylised, low poly, cartoon | plain material values, no images |
| Realistic wood, metal, stone, fabric | a Poly Haven scan, palette taken from the reference |
| White mesh (generated, scanned shape) | split into zones, then scan or values per zone |
| Procedural Blender nodes you want to keep | bake them to images |
| The person wants to paint it | unwrap, name a slot per zone, hand it over |

Present the options and let the person choose; for Poly Haven show about five per zone, each with
the `url` `search_polyhaven` returns. Use one material per physical material, with
colour, roughness and relief set independently. Do not AI-generate ground or environment art.

## Zones on an untextured mesh
Classify faces, colour the zones loudly, look, and ask the person before putting textures on.
`view_model` shows the zones once imported; `inspect_model` gives object names first.
```python
o = common.join(common.mesh_objects())
o.data.materials.clear()
for name, rgb in (("zone_top", (0.8, 0.05, 0.05)), ("zone_side", (0.05, 0.1, 0.8)),
                  ("zone_under", (0.05, 0.6, 0.05))):
    o.data.materials.append(common.material(name, rgb))
zs = [v.co.z for v in o.data.vertices]
low, height = min(zs), max(zs) - min(zs)
for f in o.data.polygons:
    at = (f.center.z - low) / height
    f.material_index = 0 if f.normal.z > 0.7 else 2 if f.normal.z < -0.7 else 1
    # legs: vertical and at < 0.25; backrest: vertical and at > 0.5 ...
print("faces per zone", [sum(f.material_index == i for f in o.data.polygons) for i in range(3)])
```
Say what you read in the picture ("red = seat, wood; blue = legs, wood; green = cushion, fabric").
On a monolithic generated mesh the zones may need hand adjustment.

## A Poly Haven set
Fetch it with `polyhaven.fetch` (change-asset skill, `references/blender-mcp.md` § Poly Haven), id from `search_polyhaven`; names of maps differ between assets, so print them.
Use the OpenGL normal map (`nor_gl`), never `nor_dx`.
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
With several materials, replace only the slot you mean. Rename the material to `M_Type_Variant`.
If the person says "the wood is too light", search another and swap.

## Which maps glTF keeps
| Map | In the GLB? |
|---|---|
| Diffuse (base colour) | yes |
| Roughness | yes, packed metallic-roughness |
| Normal (`nor_gl`) | yes |
| Metallic | yes, packed |
| Ambient occlusion on its own | no, dropped silently |
| Displacement, height | no slot at all: bake into the normal or drop it deliberately |
| ARM / ORM packed, not wired | no |

Measured on a walnut veneer: 7 maps downloaded, 3 survived. "More than one shader node tex image
used for a texture" in the log (Blender's output) means information was lost. Compare what the
material has with what the model ends up with (`inspect_model`), not only the node types.

## Value recipes (Principled BSDF)
Colours here are linear. No images: fast, light, consistent for stylised work.
```python
def mat(name, color, roughness=0.6, metallic=0.0, **inputs):
    m = common.material(name, color, roughness, metallic)
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    for key, value in inputs.items():
        bsdf.inputs[key.replace("_", " ")].default_value = value
    return m

mat("M_Metal_Gold", (1.0, 0.766, 0.336), 0.2, 1.0)    # roughness 0.1 mirror, 0.4 brushed
# silver (0.972, 0.960, 0.915)  copper (0.955, 0.637, 0.538)  iron (0.560, 0.570, 0.580)
mat("M_Glass_Clear", (1, 1, 1), 0.0, Transmission_Weight=1.0, IOR=1.45)   # >0 roughness = frosted
mat("M_Fabric_Cotton", (0.07, 0.02, 0.006), 0.9, Sheen_Weight=0.5, Sheen_Roughness=0.5)
mat("M_Neon_Blue", (0, 0, 0), 0.5, Emission_Color=(0.0, 0.2, 1.0, 1.0), Emission_Strength=5.0)
mat("M_Skin", (0.6, 0.32, 0.23), 0.4, Subsurface_Weight=0.5, Subsurface_Radius=(1.0, 0.2, 0.1))
```
| Property | In glTF? |
|---|---|
| Base colour, metallic, roughness, normal | yes |
| Emission | yes |
| Transmission, IOR, sheen, coat | yes, as extensions some viewers ignore |
| Subsurface scattering | no: bake the look into the base colour |
| Toon (Shader to RGB) | no: Blender preview only |

## Painting by hand
When the person wants to paint it: unwrap (`common.ensure_uvs(obj)`), give each zone its own named
slot, then `export_model(asset_id, version, "blend")`. They paint in Blender or their own tool; a
model saved into the project folder comes back with `import_project_model` as a new asset.

## Bake procedural materials to images
Bake when the material audit finds procedural nodes, typically on a scripted model. For noise, voronoi, colour ramps or Pointiness wear you want in the game. Images are packed; no
file is written. Cycles is used.
```python
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 16

def bake(obj, kind, size=1024):
    """kind: DIFFUSE (colour only), ROUGHNESS, NORMAL or EMIT."""
    common.ensure_uvs(obj)
    img = bpy.data.images.new(f"T_{obj.name}_{kind.lower()}", size, size, alpha=False)
    if kind in ("ROUGHNESS", "NORMAL"):
        img.colorspace_settings.name = "Non-Color"
    nodes = []
    for slot in obj.material_slots:                 # each material bakes into the same image
        node = slot.material.node_tree.nodes.new("ShaderNodeTexImage")
        node.image = img
        slot.material.node_tree.nodes.active = node
        nodes.append(node)
    common.select_only([obj])
    extra = {"pass_filter": {"COLOR"}} if kind == "DIFFUSE" else {}
    bpy.ops.object.bake(type=kind, margin=8, **extra)
    img.pack()
    for slot, node in zip(obj.material_slots, nodes):
        slot.material.node_tree.nodes.remove(node)
    return img

for obj in common.mesh_objects():   # only the objects whose materials are procedural
    color, rough, normal = (bake(obj, k) for k in ("DIFFUSE", "ROUGHNESS", "NORMAL"))
    new = common.material(f"M_{obj.name}_Baked", (1, 1, 1))
    nt = new.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")

    def tex(img):
        node = nt.nodes.new("ShaderNodeTexImage")
        node.image = img
        return node.outputs["Color"]

    nt.links.new(tex(color), bsdf.inputs["Base Color"])
    nt.links.new(tex(rough), bsdf.inputs["Roughness"])
    bump = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(tex(normal), bump.inputs["Color"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    obj.data.materials.clear()                      # the procedural materials go
    obj.data.materials.append(new)
```
Then run the material audit and `view_model` to compare before and after. A metal's colour bakes black under `DIFFUSE`: set
Metallic to 0 for the colour bake, or bake it through an Emission shader, converting linear to
sRGB. Without that a baked wear layer exported black.

## Checks
`check_model(asset_id, version, "uv")`: box projection and generated coordinates do not export, so
map through UVs; smart-projected UVs cut grain in random directions. Look at the render.
If an AI provider could texture it (`list_providers`), say so; never a paid one without the
person asking.
