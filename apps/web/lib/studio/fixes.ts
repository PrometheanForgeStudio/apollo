/** What to do about a check that did not pass, and for the mechanical ones a script that does it.
 * A script is only queued: it runs after a person has read and approved it, as any other. */

import type { ValidationCheck, ValidationReport } from "@/lib/studio/types"

export type Fix = {
  id: string
  label: string
  found: string
  how: string
  script?: string
}

const GROUND = `objs = common.mesh_objects()
common.apply_transforms(objs)
lo, hi = common.bounds(objs)
move = mathutils.Matrix.Translation((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z))
for o in objs:
    o.data.transform(move)
`

const NORMALS = `for o in common.mesh_objects():
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()
`

const UVS = `for o in common.mesh_objects():
    common.ensure_uvs(o)
`

const MATERIAL = `plain = common.material("Plain", (0.6, 0.6, 0.6))
for o in common.mesh_objects():
    if not o.data.materials:
        o.data.materials.append(plain)
    else:
        for i, m in enumerate(o.data.materials):
            if m is None:
                o.data.materials[i] = plain
`

const height = (metres: number) => `objs = common.mesh_objects()
common.apply_transforms(objs)
lo, hi = common.bounds(objs)
grow = mathutils.Matrix.Scale(${metres} / (hi.z - lo.z), 4)
for o in objs:
    o.data.transform(grow)
`

const textures = (limit: number) => `def fit(n):
    size = 1
    while size * 2 <= min(n, ${limit}):
        size *= 2
    return size

for image in bpy.data.images:
    w, h = image.size
    if w and h and (fit(w), fit(h)) != (w, h):
        image.scale(fit(w), fit(h))
        image.pack()
        print("resized", image.name, w, h, "->", fit(w), fit(h))
`

const triangles = (budget: number) => `objs = common.mesh_objects()
have = common.triangles(objs)
ratio = min(1.0, ${budget} / max(have, 1))
for o in objs:
    common.select_only([o])
    modifier = o.modifiers.new("fewer", "DECIMATE")
    modifier.ratio = ratio
    modifier.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=modifier.name)
print("triangles", have, "->", common.triangles(objs))
`

const HOW: Record<string, string> = {
  "glb.parse": "The file cannot be read. Make it again or bring in another.",
  "glb.structure": "Export it again from the tool that made it.",
  "mesh.present": "The file holds no triangles. Make or bring in a model.",
  "mesh.finite": "Delete or rebuild the vertices with broken positions.",
  "mesh.triangles":
    "Use fewer triangles if the game needs it. Look at the shape after: thin parts suffer first.",
  "mesh.normals": "Recalculate the normals so every face points outwards.",
  "mesh.uvs": "Unwrap the parts that have no UVs.",
  "material.assigned": "Give every part a material.",
  "texture.size": "Resize the textures to a power of two within the limit.",
  "texture.external": "Pack the textures into the file.",
  "scale.height": "Scale the model to its real size in metres.",
  "origin.base": "Move it so the lowest point is on the floor.",
  "origin.centred": "Move it so it stands over the origin.",
  "extensions.required":
    "Export without the extensions the engine does not read.",
}

function script(check: ValidationCheck, rigged: boolean) {
  const expected = String(check.expected ?? "")
  const number = Number.parseFloat(expected.replace(/^<= */, ""))
  // Moving or rebuilding a skinned mesh by script would break its rig: ask for those by note.
  if (check.id === "mesh.uvs") return UVS
  if (check.id === "material.assigned") return MATERIAL
  if (check.id === "texture.size") {
    const limit = /<= *(\d+)px/.exec(check.label)?.[1]
    return textures(limit ? Number(limit) : 2048)
  }
  if (rigged) return undefined
  if (check.id === "origin.base" || check.id === "origin.centred") return GROUND
  if (check.id === "mesh.normals") return NORMALS
  if (check.id === "scale.height" && expected.includes("±") && number > 0)
    return height(number)
  if (check.id === "mesh.triangles" && expected.startsWith("<=") && number > 0)
    return triangles(number)
  return undefined
}

export function fixesFor(report: ValidationReport): Fix[] {
  const skin = report.checks.find((c) => c.id === "skin.absent")?.measured as
    { joints?: number } | undefined
  const rigged = !!skin?.joints
  return report.checks
    .filter((c) => c.status === "fail" && HOW[c.id])
    .map((c) => ({
      id: c.id,
      label: c.label,
      found: `measured ${JSON.stringify(c.measured)}, expected ${JSON.stringify(c.expected)}`,
      how: HOW[c.id]!,
      script: script(c, rigged),
    }))
}
