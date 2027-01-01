# Animating props (doors, lids, wheels, levers)

Adapted from blender-kiln. Only rigid moving parts. For rigging and animating characters and
creatures, use the animate-asset skill.

## Rules
1. The moving part is its own object. If the model is one joined mesh, say so first: splitting
   it is a change the person should agree to.
2. Put the object's origin on the hinge or axle, then rotate the object.
3. Check the sign: print where a far point of the part ends up at +0.2 rad. Never assume it.
4. A loop ends on a key equal to the first: frames 1 to 49, key 49 = key 1.
5. A part turning less than 180 degrees between two keys turns the short way. A full turn needs
   keys at least every 120 degrees.
6. Every part that must follow (handle, hinge pin) is parented to the moving object.

## Example: open a lid
```python
import math
lid = max(common.mesh_objects(), key=lambda o: common.bounds([o])[1].z)  # the highest part
lo, hi = common.bounds([lid])
hinge = mathutils.Vector(((lo.x + hi.x) / 2, hi.y, lo.z))   # back bottom edge

# move the origin to the hinge without moving the mesh (part with no parent and no children)
lid.data = lid.data.copy()
world = lid.matrix_world.copy()
lid.data.transform(mathutils.Matrix.Translation(-hinge) @ world)
lid.matrix_world = mathutils.Matrix.Translation(hinge)
lid.rotation_mode = "XYZ"

front = mathutils.Vector((0, lo.y - hi.y, 0))
z = (mathutils.Matrix.Rotation(0.2, 3, "X") @ front).z
sign = 1 if z > 0 else -1
print("opening sign", sign)

for frame, degrees in ((1, 0), (8, -3), (25, 110), (33, 100)):
    lid.rotation_euler.x = sign * math.radians(degrees)
    lid.keyframe_insert("rotation_euler", frame=frame)
bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, 33
bpy.context.scene.frame_set(1)
lid.animation_data.action.name = "Open"
```
The negative key is a small anticipation; 110 then 100 is an overshoot. Drop them for a
mechanical movement.

## After the run
`view_model` shows still images, so it may not show the motion. Say that you have not seen it
move and ask the person to play it in the web app. Each keyed object may export as its own clip.
To pose a check view, submit a version keyed or posed open only if the person asks for it.
