# Naming

Adapted from blender-kiln. Follow the project's own convention if it has one.

| Thing | Pattern | Example |
|---|---|---|
| Static mesh | `SM_Name` | `SM_WoodenChair` |
| Skinned mesh | `SK_Name` | `SK_Guard` |
| Part | `SM_Name_Part_01` | `SM_WoodenChair_Leg_01` |
| Mesh data | object name + `_Mesh` | `SM_WoodenChair_Mesh` |
| Material | `M_Type_Variant` | `M_Wood_Oak` |
| Texture | `T_Name_D`, `_N`, `_R`, `_M`, `_ORM`, `_E` | `T_Oak_D` |
| Clip | the motion | `Open`, `Idle` |

- PascalCase. No spaces, accents or special characters. Dots disappear on glTF export
  (`Leg.001` becomes `Leg001`).
- Do not rename parts of an existing model without asking: game code may use the names.
