"""Split a prop sheet (one GLB holding several separate props) into one GLB per prop.

Run by Blender: blender -b --factory-startup --python this -- '<json>'
Args (JSON): input, out_dir, report.

The grouping of loose parts and the reading order are adapted from image-to-3dlab
(Apache-2.0, commit 019edc4, scripts/blender_split_props.py); see THIRD_PARTY_NOTICES.md.
Standing each prop up, scaling and reducing it is left to process_mesh.py.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

MIN_SHARE = 0.01  # loose parts holding less of the faces than this are crumbs
Box = tuple  # ((min x, y, z), (max x, y, z))


def boxes_touch(a: Box, b: Box, margin: float) -> bool:
    """Do two boxes overlap in the front view (X and Z), give or take ``margin``?

    Depth is ignored on purpose: parts of one prop sit at different depths, while two
    props on a sheet never share a front-view cell.
    """
    (alo, ahi), (blo, bhi) = a, b
    return all(alo[i] - margin <= bhi[i] and blo[i] - margin <= ahi[i] for i in (0, 2))


def group_touching(boxes: list[Box], margin: float) -> list[list[int]]:
    """Indices of parts that belong together, found by chaining touching boxes."""
    parent = list(range(len(boxes)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            if find(i) != find(j) and boxes_touch(boxes[i], boxes[j], margin):
                parent[find(i)] = find(j)
    groups: dict[int, list[int]] = {}
    for i in range(len(boxes)):
        groups.setdefault(find(i), []).append(i)
    return sorted(groups.values(), key=lambda g: g[0])


def keep_large(face_counts: list[int], share: float = MIN_SHARE) -> list[int]:
    """Indices of parts with at least ``share`` of all the faces."""
    total = sum(face_counts)
    return [i for i, n in enumerate(face_counts) if n >= share * total]


def front_overlap(a: Box, b: Box, margin: float) -> float:
    """The area two boxes share in the front view (X and Z), each grown by ``margin``."""
    (alo, ahi), (blo, bhi) = a, b
    area = 1.0
    for i in (0, 2):
        area *= max(0.0, min(ahi[i], bhi[i]) - max(alo[i], blo[i]) + 2 * margin)
    return area


def group_parts(boxes: list[Box], face_counts: list[int], margin: float,
                share: float = MIN_SHARE) -> list[list[int]]:
    """Which loose parts make up each prop, crumbs left out.

    Parts with at least ``share`` of the faces are chained by touching boxes. The small
    ones are chained among themselves, and each such cluster joins the one prop it
    overlaps most. Chaining everything together let one speck that touched two props
    weld them into one. A cluster touching no prop stays on its own, and is kept only
    if it has ``share`` of the faces between its parts.
    """
    large = keep_large(face_counts, share)
    small = [i for i in range(len(boxes)) if i not in set(large)]

    def chains(members: list[int]) -> list[list[int]]:
        return [[members[i] for i in group]
                for group in group_touching([boxes[m] for m in members], margin)]

    props = chains(large)
    joins, alone = [], []
    for cluster in chains(small):
        contact = [(front_overlap(boxes[s], boxes[m], margin), -p)
                   for p, prop in enumerate(props) for m in prop for s in cluster
                   if boxes_touch(boxes[s], boxes[m], margin)]
        if contact:
            joins.append((-max(contact)[1], cluster))
        else:
            alone.append(cluster)
    for p, cluster in joins:
        props[p] += cluster
    total = sum(face_counts)
    kept = props + [c for c in alone if sum(face_counts[i] for i in c) >= share * total]
    return sorted((sorted(group) for group in kept), key=lambda group: group[0])


def reading_order(centres: list[tuple[float, float]], heights: list[float],
                  left_is_plus_x: bool = True) -> list[int]:
    """Indices ordered like reading the source image: top row first, left to right.

    ``centres`` are (x, z) in Blender space. A new row starts when a prop's centre sits
    more than half the tallest prop below the top of the current row; within a row, the
    viewer's left is +X, or -X for a sheet turned to face front. Measured from the row's top, not from the prop before, so a row
    that sags a little per prop cannot creep into the next one.
    """
    if not centres:
        return []
    tolerance = 0.5 * max(heights)
    by_height = sorted(range(len(centres)), key=lambda i: -centres[i][1])
    rows, current = [], [by_height[0]]
    for i in by_height[1:]:
        if centres[current[0]][1] - centres[i][1] < tolerance:
            current.append(i)
        else:
            rows.append(current)
            current = [i]
    rows.append(current)
    side = -1.0 if left_is_plus_x else 1.0
    return [i for row in rows for i in sorted(row, key=lambda i: side * centres[i][0])]


def main() -> None:
    import bpy
    import numpy as np
    from mathutils import Matrix

    import common

    a = common.args()
    common.empty_scene()
    # Merged vertices: glTF splits them along every UV seam, which would make each UV island a part.
    bpy.ops.import_scene.gltf(filepath=a["input"], merge_vertices=True)
    meshes = common.mesh_objects()
    if not meshes:
        raise SystemExit("the GLB has no mesh")
    common.apply_transforms(meshes)
    for obj in meshes:
        common.select_only([obj])
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.separate(type="LOOSE")
        bpy.ops.object.mode_set(mode="OBJECT")
    parts = common.mesh_objects()

    def bounds(obj):
        co = np.empty(len(obj.data.vertices) * 3)
        obj.data.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        return tuple(co.min(0).tolist()), tuple(co.max(0).tolist())

    boxes = [bounds(p) for p in parts]
    extent = max(max(hi[i] for _, hi in boxes) - min(lo[i] for lo, _ in boxes) for i in range(3))
    groups = group_parts(boxes, [len(p.data.polygons) for p in parts], margin=0.01 * extent)
    props = []
    for group in groups:
        members = [parts[i] for i in group]
        common.select_only(members)
        if len(members) > 1:
            bpy.ops.object.join()
        props.append(bpy.context.view_layer.objects.active)
    for i, part in enumerate(parts):
        if not any(i in group for group in groups):
            bpy.data.objects.remove(part)

    boxes = [bounds(p) for p in props]
    centres = [((lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2) for lo, hi in boxes]
    heights = [hi[2] - lo[2] for lo, hi in boxes]
    # The sheet faces glTF's front, so the viewer's left is -X.
    order = reading_order(centres, heights, left_is_plus_x=False)
    record = []
    for number, index in enumerate(order, 1):
        obj, (lo, hi) = props[index], boxes[index]
        name = f"prop_{number:02d}"
        obj.data.transform(Matrix.Translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])))
        common.select_only([obj])
        bpy.ops.export_scene.gltf(filepath=os.path.join(a["out_dir"], name + ".glb"),
                                  export_format="GLB", use_selection=True)
        record.append({"name": name, "height": round(heights[index], 5), "triangles": common.triangles([obj])})
    common.write_report(a["report"], {"blender": bpy.app.version_string, "loose_parts": len(parts), "props": record})


if __name__ == "__main__":
    main()
