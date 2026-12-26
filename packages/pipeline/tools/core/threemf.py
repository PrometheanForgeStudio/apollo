"""Turn a GLB into files for 3D printing: binary STL and 3MF.

glTF is y-up in metres; both outputs are z-up in millimetres. All triangles of the default scene are
read with their node transforms (a skinned mesh in its rest pose). Geometry only: no colour, and
nothing is repaired, so a model with holes stays one.
"""

from __future__ import annotations

import math
import struct
import zipfile
from pathlib import Path

from tools.core import glb

_COMPRESSION = ("KHR_draco_mesh_compression", "EXT_meshopt_compression", "KHR_meshopt_compression")
_IDENTITY = [1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0]

_CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
    '</Types>')
_RELS = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rel0" Target="/3D/3dmodel.model" '
    'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
    '</Relationships>')


def _values(doc: dict, binary: bytes, index: int):
    accessor = doc["accessors"][index]
    if "sparse" in accessor:
        raise glb.GlbError("sparse accessors are not supported; export the model without them")
    if "bufferView" not in accessor:
        raise glb.GlbError(f"accessor {index} has no data")
    extensions = doc["bufferViews"][accessor["bufferView"]].get("extensions", {})
    if any(name in extensions for name in _COMPRESSION):
        raise glb.GlbError("meshopt-compressed geometry is not supported; export the model uncompressed")
    report = glb.GlbReport("", 0, None, None)
    _, values = glb._accessor_view(doc, binary, index, report)
    if values is None:
        raise glb.GlbError("; ".join(report.errors) or f"accessor {index} could not be read")
    return values


def _primitive(doc: dict, binary: bytes, primitive: dict):
    """(positions, triangles as index triples), or None for points and lines."""
    mode = primitive.get("mode", 4)
    if mode not in (4, 5, 6):
        return None
    extensions = primitive.get("extensions", {})
    if "KHR_draco_mesh_compression" in extensions:
        raise glb.GlbError("Draco-compressed geometry is not supported; export the model uncompressed")
    if "POSITION" not in primitive.get("attributes", {}):
        return None
    index = primitive["attributes"]["POSITION"]
    accessor = doc["accessors"][index]
    if accessor["componentType"] != 5126 or accessor["type"] != "VEC3":
        raise glb.GlbError("vertex positions must be float VEC3; export the model without quantization")
    flat = _values(doc, binary, index)
    if not all(map(math.isfinite, flat)):
        raise glb.GlbError("the model has vertex positions that are not finite numbers")
    positions = [tuple(flat[i:i + 3]) for i in range(0, len(flat), 3)]
    order = _values(doc, binary, primitive["indices"]) if "indices" in primitive else range(len(positions))
    if len(order) and max(order) >= len(positions):
        raise glb.GlbError("an index points past the last vertex")
    if mode == 4:
        triangles = [(order[i], order[i + 1], order[i + 2]) for i in range(0, len(order) - 2, 3)]
    elif mode == 5:  # every other triangle of a strip is wound the other way
        triangles = [(order[i], order[i + 1 + i % 2], order[i + 2 - i % 2]) for i in range(len(order) - 2)]
    else:
        triangles = [(order[0], order[i], order[i + 1]) for i in range(1, len(order) - 1)]
    return positions, triangles


def _placed(doc: dict, binary: bytes):
    """(mesh index, matrix) for every mesh the default scene places."""
    nodes = doc.get("nodes", [])
    scenes = doc.get("scenes", [])
    if scenes:
        roots = scenes[doc.get("scene", 0)].get("nodes", [])
    else:
        children = {c for node in nodes for c in node.get("children", [])}
        roots = [i for i in range(len(nodes)) if i not in children]
    world: dict[int, list[float]] = {}
    stack = [(root, _IDENTITY) for root in reversed(roots)]
    while stack:
        index, parent = stack.pop()
        if index >= len(nodes) or index in world:
            raise glb.GlbError("the node tree is broken (missing node or a node used twice)")
        world[index] = glb._mat_mul(parent, glb._node_matrix(nodes[index]))
        stack.extend((child, world[index]) for child in reversed(nodes[index].get("children", [])))
    for index, matrix in world.items():
        node = nodes[index]
        if "mesh" not in node:
            continue
        if "skin" in node:  # the node's own transform does not apply; rest pose is joint x inverse bind
            skin = doc["skins"][node["skin"]]
            joint = skin["joints"][0]
            if joint in world:
                bind = (list(_values(doc, binary, skin["inverseBindMatrices"])[:16])
                        if "inverseBindMatrices" in skin else _IDENTITY)
                matrix = glb._mat_mul(world[joint], bind)
        yield node["mesh"], matrix


def _mesh(path) -> tuple[list[tuple[float, float, float]], list[tuple[int, int, int]]]:
    """Every part of `parts` in one list of vertices and triangles."""
    vertices: list[tuple[float, float, float]] = []
    triangles: list[tuple[int, int, int]] = []
    for _, own, faces in parts(path):
        first = len(vertices)
        vertices += own
        triangles += [(a + first, b + first, c + first) for a, b, c in faces]
    return vertices, triangles


def parts(path) -> list[tuple[str, list, list]]:
    """One (name, vertices, triangles) for each placed mesh.

    Shared vertices (z-up millimetres) and triangles. Vertices at the same place within one placed
    mesh are one vertex, so UV and material seams do not split the surface."""
    data = Path(path).read_bytes()
    if len(data) < 20 or struct.unpack_from("<II", data) != (glb.GLB_MAGIC, 2):
        raise glb.GlbError("not a binary glTF 2.0 file")
    doc, binary = glb._load(path)
    found: list[tuple[str, list, list]] = []
    cache: dict[int, list] = {}
    for mesh, m in _placed(doc, binary):
        vertices: list[tuple[float, float, float]] = []
        triangles: list[tuple[int, int, int]] = []
        if mesh not in cache:
            cache[mesh] = [part for p in doc["meshes"][mesh].get("primitives", [])
                           if (part := _primitive(doc, binary, p))]
        mirrored = (m[0] * (m[5] * m[10] - m[6] * m[9]) - m[4] * (m[1] * m[10] - m[2] * m[9])
                    + m[8] * (m[1] * m[6] - m[2] * m[5])) < 0
        welded: dict[tuple, int] = {}
        for positions, faces in cache[mesh]:
            remap = []
            for position in positions:
                x, y, z = glb._transform(m, position)
                point = tuple(round(v, 5) + 0.0 for v in (x * 1000, -z * 1000, y * 1000))
                if point not in welded:
                    welded[point] = len(vertices)
                    vertices.append(point)
                remap.append(welded[point])
            for a, b, c in faces:
                face = (remap[a], remap[c], remap[b]) if mirrored else (remap[a], remap[b], remap[c])
                if len(set(face)) == 3:  # 3MF refuses a triangle that names a vertex twice
                    triangles.append(face)
        if triangles:
            used = sorted({i for face in triangles for i in face})
            renumber = {old: new for new, old in enumerate(used)}
            name = doc["meshes"][mesh].get("name") or f"part-{len(found) + 1}"
            found.append((name, [vertices[i] for i in used], [tuple(renumber[i] for i in face) for face in triangles]))
    if not found:
        raise glb.GlbError("the model has no triangles to print")
    return found


def _report(path, vertices, triangles) -> dict:
    return {"path": str(path), "triangles": len(triangles), "vertices": len(vertices),
            "size_mm": [round(max(axis) - min(axis), 5) for axis in zip(*vertices)]}


def _stl(vertices, triangles) -> bytes:
    out = bytearray(b"Apollo STL, millimetres, z-up".ljust(80, b" "))
    out += struct.pack("<I", len(triangles))
    for face in triangles:
        a, b, c = (vertices[i] for i in face)
        u = [b[k] - a[k] for k in range(3)]
        v = [c[k] - a[k] for k in range(3)]
        normal = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        length = math.hypot(*normal)
        normal = [n / length for n in normal] if length else [0.0, 0.0, 0.0]
        out += struct.pack("<12fH", *normal, *a, *b, *c, 0)
    return bytes(out)


def glb_to_stl(glb_path: Path, stl_path: Path) -> dict:
    """Write a binary STL. Returns {"path", "triangles", "vertices", "size_mm"}."""
    vertices, triangles = _mesh(glb_path)
    Path(stl_path).write_bytes(_stl(vertices, triangles))
    return _report(stl_path, vertices, triangles)


def glb_to_stl_parts(glb_path: Path, zip_path: Path) -> None:
    """A zip with one STL for each part, all where they sit in the model."""
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for n, (name, vertices, triangles) in enumerate(parts(glb_path), 1):
            safe = "".join(c if c.isalnum() or c in "-_" else "-" for c in name)[:60]
            archive.writestr(f"{n:02d}-{safe}.stl", _stl(vertices, triangles))


def glb_to_3mf(glb_path: Path, path_3mf: Path) -> dict:
    """Write a 3MF with one object for each part, so a slicer can move and colour them apart.
    Returns {"path", "triangles", "vertices", "size_mm"}."""
    found = parts(glb_path)
    objects = []
    for n, (name, vertices, triangles) in enumerate(found, 1):
        safe = "".join(c for c in name if c.isalnum() or c in " -_.")[:60]
        objects += [f'<object id="{n}" type="model" name="{safe}"><mesh><vertices>',
                    *(f'<vertex x="{x:.5f}" y="{y:.5f}" z="{z:.5f}"/>' for x, y, z in vertices),
                    "</vertices><triangles>",
                    *(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in triangles),
                    "</triangles></mesh></object>"]
    model = "".join([
        '<?xml version="1.0" encoding="UTF-8"?>\n',
        '<model unit="millimeter" xml:lang="en-US" '
        'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">',
        "<resources>", *objects, "</resources><build>",
        *(f'<item objectid="{n}"/>' for n in range(1, len(found) + 1)),
        "</build></model>"])
    with zipfile.ZipFile(path_3mf, "w") as archive:
        for name, text in (("[Content_Types].xml", _CONTENT_TYPES), ("_rels/.rels", _RELS),
                           ("3D/3dmodel.model", model)):
            info = zipfile.ZipInfo(name)  # a fixed date, so the same model gives the same file
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, text)
    vertices, triangles = _mesh(glb_path)
    return _report(path_3mf, vertices, triangles)
