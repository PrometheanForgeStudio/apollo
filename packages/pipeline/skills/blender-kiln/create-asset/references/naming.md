# Naming

Adapted from blender-kiln. Follow the project's own convention if it has one.

PascalCase with a prefix inside the model. Apollo names the files it exports itself.

## Objects

| Thing | Pattern | Example |
|---|---|---|
| Static mesh | `SM_Name` | `SM_WoodenChair`, `SM_Rock_Large` |
| Skinned mesh | `SK_Name` | `SK_Guard` |
| Part | `SM_Name_Part_01` | `SM_WoodenChair_Leg_01` |
| Variant | `_01`, `_02` | `SM_WoodenChair_02` |
| Level of detail | `_LOD0`, `_LOD1` | `SM_WoodenChair_LOD0` |
| Animation clip | `A_Name_Motion` or the motion | `A_Character_Run`, `Open`, `Idle` |
| Mesh data | the object's name + `_Mesh` | `SM_WoodenChair_Mesh` |

## Materials and textures

Materials `M_Type_Variant`: `M_Wood_Oak`, `M_Metal_RustedSteel`, `M_Fabric_Leather_Brown`.

Textures `T_Name_Suffix`: `_D` or `_BaseColor` albedo, `_N` normal, `_R` roughness, `_M` metallic,
`_AO` occlusion, `_ORM` packed, `_E` emissive, `_H` height. Powers of two. Normal, roughness, metallic
and occlusion are Non-Color data.

No spaces, accents or special characters. `export_model(..., "stl-parts")` names each file after its
object, so name printed parts for what they are (the person's language is fine there). Collections
(`Props_Medieval`) only organise a `.blend`; do not rely on them in a GLB.

## New and imported models

A model you build is named as above from the start. A new import is renamed to the convention in its
first cleanup script (it arrives under the source file's name, such as `ClassicNightstand_01`).
**Do not rename parts of a model already used without asking**: game code may look them up by name.

```python
def apply_naming(obj, asset_name, prefix="SM"):
    """Object and mesh data to the convention; materials get the M_ prefix."""
    obj.name = f"{prefix}_{asset_name}"
    obj.data.name = f"{prefix}_{asset_name}_Mesh"
    for slot in obj.material_slots:
        if slot.material and not slot.material.name.startswith("M_"):
            slot.material.name = f"M_{slot.material.name}"

meshes = common.mesh_objects()
for i, o in enumerate(meshes, 1):
    apply_naming(o, "Chair" if len(meshes) == 1 else f"Chair_Part_{i:02d}")
```

## Names change on glTF export

| Change | In Blender | In the GLB |
|---|---|---|
| Spaces become underscores | `RINGS ball L` | `RINGS_ball_L` |
| Dots are removed | `Sphere.003` | `Sphere003` |
| Both | `RINGS L.001` | `RINGS_L001` |
| Trailing space | `RINGS S ` | `RINGS_S_` |

When the engine's code looks up a mesh by name, check it on the version with `inspect_model`, not in
your script. In a script:

```python
for o in bpy.data.objects:
    exported = o.name.replace(" ", "_").replace(".", "")
    if exported != o.name:
        print(repr(o.name), "->", repr(exported))
```
