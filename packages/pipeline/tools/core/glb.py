"""Read a binary glTF (GLB) and measure it: no dependencies, works anywhere Python does.

It reads what validation needs (counts, attributes, bounds, materials, images, index ranges,
skins, animations) and reports structural errors it finds on the way. It is not a full glTF
validator; Khronos glTF-Validator remains the reference (see docs/ASSET_QUALITY.md).
"""

from __future__ import annotations

import json
import math
import struct
from array import array
from dataclasses import asdict, dataclass, field
from pathlib import Path

GLB_MAGIC = 0x46546C67
CHUNK_JSON = 0x4E4F534A
CHUNK_BIN = 0x004E4942
COMPONENT = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
TYPE_SIZE = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}


class GlbError(ValueError):
    pass


@dataclass
class Primitive:
    mesh: str
    vertices: int
    triangles: int
    mode: int
    attributes: list[str]
    material: int | None
    index_max: int | None = None


@dataclass
class ImageInfo:
    index: int
    name: str | None
    mime: str | None
    width: int | None
    height: int | None
    bytes: int
    external_uri: str | None = None


@dataclass
class GlbReport:
    path: str
    size_bytes: int
    generator: str | None
    version: str | None
    meshes: int = 0
    nodes: int = 0
    primitives: list[Primitive] = field(default_factory=list)
    materials: list[dict] = field(default_factory=list)
    images: list[ImageInfo] = field(default_factory=list)
    textures: int = 0
    skins: int = 0
    joints: int = 0
    animations: list[dict] = field(default_factory=list)
    bounds_min: list[float] | None = None
    bounds_max: list[float] | None = None
    extensions_used: list[str] = field(default_factory=list)
    extensions_required: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    non_finite_positions: int = 0

    @property
    def triangles(self) -> int:
        return sum(p.triangles for p in self.primitives)

    @property
    def vertices(self) -> int:
        return sum(p.vertices for p in self.primitives)

    @property
    def size(self) -> list[float] | None:
        if self.bounds_min is None or self.bounds_max is None:
            return None
        return [round(b - a, 6) for a, b in zip(self.bounds_min, self.bounds_max)]

    def to_dict(self) -> dict:
        d = asdict(self)
        d.update(triangles=self.triangles, vertices=self.vertices, size=self.size)
        return d


def _mat_mul(a: list[float], b: list[float]) -> list[float]:
    # column-major 4x4
    return [sum(a[k * 4 + r] * b[c * 4 + k] for k in range(4)) for c in range(4) for r in range(4)]


def _node_matrix(node: dict) -> list[float]:
    if "matrix" in node:
        return list(node["matrix"])
    t = node.get("translation", [0, 0, 0])
    x, y, z, w = node.get("rotation", [0, 0, 0, 1])
    s = node.get("scale", [1, 1, 1])
    r = [1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w), 0,
         2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w), 0,
         2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y), 0,
         0, 0, 0, 1]
    for col in range(3):
        for row in range(3):
            r[col * 4 + row] *= s[col]
    r[12], r[13], r[14] = t
    return r


def _transform(m: list[float], p: tuple[float, float, float]) -> tuple[float, float, float]:
    x, y, z = p
    return (m[0] * x + m[4] * y + m[8] * z + m[12],
            m[1] * x + m[5] * y + m[9] * z + m[13],
            m[2] * x + m[6] * y + m[10] * z + m[14])


def _image_size(data: bytes) -> tuple[int | None, int | None]:
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        return struct.unpack(">II", data[16:24])
    if data[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            length = struct.unpack(">H", data[i + 2:i + 4])[0]
            if marker in (0xC0, 0xC1, 0xC2):
                h, w = struct.unpack(">HH", data[i + 5:i + 9])
                return w, h
            i += 2 + length
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return None, None
    return None, None


def read(path: Path) -> GlbReport:
    raw = Path(path).read_bytes()
    report = GlbReport(path=str(path), size_bytes=len(raw), generator=None, version=None)
    if len(raw) < 20:
        raise GlbError("file is too small to be a GLB")
    magic, version, length = struct.unpack("<III", raw[:12])
    if magic != GLB_MAGIC:
        raise GlbError("not a GLB (bad magic)")
    if version != 2:
        raise GlbError(f"GLB container version {version}, expected 2")
    if length != len(raw):
        report.errors.append(f"header length {length} != file size {len(raw)}")
    offset, doc, binary = 12, None, b""
    while offset + 8 <= len(raw):
        clen, ctype = struct.unpack("<II", raw[offset:offset + 8])
        body = raw[offset + 8:offset + 8 + clen]
        if ctype == CHUNK_JSON and doc is None:
            doc = json.loads(body.decode("utf-8").rstrip(" \x00"))
        elif ctype == CHUNK_BIN and not binary:
            binary = body
        offset += 8 + clen + ((4 - clen % 4) % 4 if clen % 4 else 0)
    if doc is None:
        raise GlbError("GLB has no JSON chunk")
    _measure(doc, binary, report)
    return report


def _accessor_view(doc: dict, binary: bytes, index: int, report: GlbReport):
    acc = doc["accessors"][index]
    fmt, size = COMPONENT[acc["componentType"]]
    n = TYPE_SIZE[acc["type"]]
    count = acc["count"]
    if "bufferView" not in acc:
        return acc, None
    view = doc["bufferViews"][acc["bufferView"]]
    if view.get("buffer", 0) != 0:
        report.errors.append(f"accessor {index} uses an external buffer; not read")
        return acc, None
    start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = view.get("byteStride") or size * n
    end = start + stride * (count - 1) + size * n if count else start
    if end > len(binary) or end > view.get("byteOffset", 0) + view["byteLength"]:
        report.errors.append(f"accessor {index} reads past its bufferView/buffer")
        return acc, None
    if stride == size * n:
        values = array(fmt)
        values.frombytes(binary[start:start + size * n * count])
        if struct.pack("=H", 1) != struct.pack("<H", 1):
            values.byteswap()
        return acc, values
    values = array(fmt)
    for i in range(count):
        chunk = binary[start + i * stride:start + i * stride + size * n]
        values.frombytes(chunk)
    return acc, values


def _measure(doc: dict, binary: bytes, report: GlbReport) -> None:
    asset = doc.get("asset", {})
    report.generator = asset.get("generator")
    report.version = asset.get("version")
    if report.version != "2.0":
        report.errors.append(f"asset.version is {report.version!r}, expected '2.0'")
    report.extensions_used = doc.get("extensionsUsed", [])
    report.extensions_required = doc.get("extensionsRequired", [])
    meshes = doc.get("meshes", [])
    nodes = doc.get("nodes", [])
    report.meshes, report.nodes = len(meshes), len(nodes)
    report.materials = [{"index": i, "name": m.get("name"),
                         "base_color_texture": "baseColorTexture" in m.get("pbrMetallicRoughness", {}),
                         "normal_texture": "normalTexture" in m,
                         "metallic_roughness_texture": "metallicRoughnessTexture" in m.get("pbrMetallicRoughness", {}),
                         "alpha_mode": m.get("alphaMode", "OPAQUE"),
                         "double_sided": m.get("doubleSided", False)}
                        for i, m in enumerate(doc.get("materials", []))]
    report.textures = len(doc.get("textures", []))
    for t_index, tex in enumerate(doc.get("textures", [])):
        src = tex.get("source")
        if src is None and not tex.get("extensions"):
            report.errors.append(f"texture {t_index} has no image source")
        elif src is not None and src >= len(doc.get("images", [])):
            report.errors.append(f"texture {t_index} points at missing image {src}")
    for i, img in enumerate(doc.get("images", [])):
        if "bufferView" in img:
            view = doc["bufferViews"][img["bufferView"]]
            data = binary[view.get("byteOffset", 0):view.get("byteOffset", 0) + view["byteLength"]]
            w, h = _image_size(data)
            report.images.append(ImageInfo(i, img.get("name"), img.get("mimeType"), w, h, len(data)))
        else:
            report.images.append(ImageInfo(i, img.get("name"), img.get("mimeType"), None, None, 0, img.get("uri")))
    report.skins = len(doc.get("skins", []))
    report.joints = sum(len(s.get("joints", [])) for s in doc.get("skins", []))
    report.animations = [{"name": a.get("name"), "channels": len(a.get("channels", []))} for a in doc.get("animations", [])]
    n_materials = len(doc.get("materials", []))

    mesh_bounds: dict[int, tuple[list[float], list[float]]] = {}
    for mi, mesh in enumerate(meshes):
        lo, hi = [math.inf] * 3, [-math.inf] * 3
        for prim in mesh.get("primitives", []):
            attrs = prim.get("attributes", {})
            mode = prim.get("mode", 4)
            if "POSITION" not in attrs:
                report.errors.append(f"mesh {mi} has a primitive without POSITION")
                continue
            pos_acc, pos = _accessor_view(doc, binary, attrs["POSITION"], report)
            vcount = pos_acc["count"]
            if pos is not None:
                bad = sum(1 for v in pos if not math.isfinite(v))
                report.non_finite_positions += bad
            if "min" in pos_acc and "max" in pos_acc:
                lo = [min(a, b) for a, b in zip(lo, pos_acc["min"])]
                hi = [max(a, b) for a, b in zip(hi, pos_acc["max"])]
            elif pos is not None and vcount:
                for axis in range(3):
                    col = pos[axis::3]
                    lo[axis] = min(lo[axis], min(col))
                    hi[axis] = max(hi[axis], max(col))
            else:
                report.errors.append(f"mesh {mi} POSITION accessor has no min/max")
            index_max = None
            if "indices" in prim:
                idx_acc, idx = _accessor_view(doc, binary, prim["indices"], report)
                icount = idx_acc["count"]
                if idx is not None and len(idx):
                    index_max = max(idx)
                    if index_max >= vcount:
                        report.errors.append(f"mesh {mi} index {index_max} >= vertex count {vcount}")
            else:
                icount = vcount
            tris = icount // 3 if mode == 4 else max(icount - 2, 0) if mode in (5, 6) else 0
            mat = prim.get("material")
            if mat is not None and mat >= n_materials:
                report.errors.append(f"mesh {mi} points at missing material {mat}")
            report.primitives.append(Primitive(mesh.get("name") or f"mesh{mi}", vcount, tris, mode,
                                               sorted(attrs), mat, index_max))
        if lo[0] != math.inf:
            mesh_bounds[mi] = (lo, hi)

    # World bounds: transform each mesh AABB's corners by its node's world matrix. For a skinned
    # mesh the node's own transform is ignored (glTF 2.0 §5.25); in the rest pose its vertices go
    # through jointWorld x inverseBindMatrix, so that matrix is used instead.
    world_lo, world_hi = [math.inf] * 3, [-math.inf] * 3
    identity = [1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0]
    scenes = doc.get("scenes", [])
    roots = scenes[doc.get("scene", 0)].get("nodes", []) if scenes else list(range(len(nodes)))
    world: dict[int, list[float]] = {}
    stack = [(r, identity) for r in roots]
    seen = 0
    while stack and seen < 100000:
        seen += 1
        ni, parent = stack.pop()
        if ni >= len(nodes):
            report.errors.append(f"scene points at missing node {ni}")
            continue
        world[ni] = _mat_mul(parent, _node_matrix(nodes[ni]))
        stack.extend((c, world[ni]) for c in nodes[ni].get("children", []))

    def skin_matrix(skin_index: int) -> list[float] | None:
        skin = doc.get("skins", [])[skin_index]
        joints = skin.get("joints", [])
        if not joints or joints[0] not in world:
            return None
        ibm = identity
        if "inverseBindMatrices" in skin:
            _, values = _accessor_view(doc, binary, skin["inverseBindMatrices"], report)
            if values is not None and len(values) >= 16:
                ibm = list(values[:16])
        return _mat_mul(world[joints[0]], ibm)

    for ni, m in world.items():
        node = nodes[ni]
        if "skin" in node and node["skin"] < len(doc.get("skins", [])):
            m = skin_matrix(node["skin"]) or m
        if "mesh" in node and node["mesh"] in mesh_bounds:
            lo, hi = mesh_bounds[node["mesh"]]
            for cx in (lo[0], hi[0]):
                for cy in (lo[1], hi[1]):
                    for cz in (lo[2], hi[2]):
                        p = _transform(m, (cx, cy, cz))
                        world_lo = [min(a, b) for a, b in zip(world_lo, p)]
                        world_hi = [max(a, b) for a, b in zip(world_hi, p)]
    if world_lo[0] != math.inf:
        report.bounds_min = [round(v, 6) for v in world_lo]
        report.bounds_max = [round(v, 6) for v in world_hi]


def rename_nodes(source, target, names: dict, kind: str = "nodes") -> int:
    """Copy a GLB with its nodes (or `kind="animations"`) renamed by `names`. Returns how many changed."""
    data = Path(source).read_bytes()
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    changed = 0
    for node in doc.get(kind, []):
        new = names.get(node.get("name"))
        if new:
            node["name"], changed = new, changed + 1
    body = json.dumps(doc, separators=(",", ":")).encode()
    body += b" " * (-len(body) % 4)
    rest = data[20 + length:]
    header = struct.pack("<4sIII4s", b"glTF", 2, 20 + len(body) + len(rest), len(body), b"JSON")
    Path(target).write_bytes(header + body + rest)
    return changed


def drop_animations(source, target, names: list) -> int:
    """Copy a GLB without the animations of those names. Returns how many went."""
    data = Path(source).read_bytes()
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    had = doc.get("animations", [])
    kept = [a for a in had if a.get("name") not in names]
    if kept:
        doc["animations"] = kept
    else:
        doc.pop("animations", None)
    body = json.dumps(doc, separators=(",", ":")).encode()
    body += b" " * (-len(body) % 4)
    rest = data[20 + length:]
    header = struct.pack("<4sIII4s", b"glTF", 2, 20 + len(body) + len(rest), len(body), b"JSON")
    Path(target).write_bytes(header + body + rest)
    return len(had) - len(kept)


def rigid_parts(path) -> list[str]:
    """Meshes hung off a bone without skin weights (eyes, props): tools that read weights lose them."""
    nodes = (doc := _load(path)[0]).get("nodes", [])
    joints = {j for skin in doc.get("skins", []) for j in skin.get("joints", [])}
    return [str(nodes[c].get("name")) for j in joints for c in nodes[j].get("children", []) if "mesh" in nodes[c]]


def _points(path, limit: int) -> list[tuple[float, float, float]]:
    """About `limit` of the vertices, evenly picked, where their nodes put them."""
    doc, binary = _load(path)
    nodes = doc.get("nodes", [])
    placed: list[tuple[list[float], int]] = []

    def walk(index: int, parent: list[float] | None) -> None:
        own = _node_matrix(nodes[index])
        matrix = _mat_mul(parent, own) if parent else own
        if "mesh" in nodes[index]:
            placed.append((matrix, nodes[index]["mesh"]))
        for child in nodes[index].get("children", []):
            walk(child, matrix)

    for scene in doc.get("scenes", []):
        for root in scene.get("nodes", []):
            walk(root, None)
    parts = [(matrix, primitive["attributes"]["POSITION"]) for matrix, mesh in placed
             for primitive in doc["meshes"][mesh].get("primitives", []) if "POSITION" in primitive.get("attributes", {})]
    total = sum(doc["accessors"][i]["count"] for _, i in parts)
    step = max(1, total // limit)
    out = []
    for matrix, index in parts:
        _, values = _accessor_view(doc, binary, index, GlbReport(str(path), 0, None, None))
        if values is not None:
            out += [_transform(matrix, (values[i], values[i + 1], values[i + 2]))
                    for i in range(0, len(values), 3 * step)]
    return out


def symmetry_yaw(path, degrees: float = 0.0, reach: int = 30) -> float:
    """The extra turn about the up axis, within `reach` degrees of `degrees`, that best makes the model
    its own mirror image left to right. 0 when nothing is clearly better than not turning."""
    points = _points(path, 20000)
    if len(points) < 100:
        return 0.0
    cell = max(max(p[k] for p in points) - min(p[k] for p in points) for k in range(3)) / 40 or 1.0

    def score(extra: float) -> float:
        angle = math.radians(degrees + extra)
        c, s = math.cos(angle), math.sin(angle)
        turned = [(x * c + z * s, y, z * c - x * s) for x, y, z in points]
        middle = sum(p[0] for p in turned) / len(turned)
        filled = {(math.floor((x - middle) / cell), math.floor(y / cell), math.floor(z / cell)) for x, y, z in turned}
        sample = turned[::max(1, len(turned) // 3000)]
        hits = sum((math.floor((middle - x) / cell), math.floor(y / cell), math.floor(z / cell)) in filled
                   for x, y, z in sample)
        return hits / len(sample)

    scores = {extra: score(extra) for extra in range(-reach, reach + 1)}
    best = max(scores, key=lambda a: (scores[a], -abs(a)))
    return float(best) if scores[best] > scores[0] + 0.02 else 0.0


def turn(source, target, degrees: float) -> None:
    """Copy a GLB with everything in it turned about the up axis, under one new node."""
    data = Path(source).read_bytes()
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    half = math.radians(degrees) / 2
    nodes = doc.setdefault("nodes", [])
    for scene in doc.get("scenes", []):
        nodes.append({"name": "Facing", "rotation": [0.0, math.sin(half), 0.0, math.cos(half)],
                      "children": scene.get("nodes", [])})
        scene["nodes"] = [len(nodes) - 1]
    body = json.dumps(doc, separators=(",", ":")).encode()
    body += b" " * (-len(body) % 4)
    rest = data[20 + length:]
    header = struct.pack("<4sIII4s", b"glTF", 2, 20 + len(body) + len(rest), len(body), b"JSON")
    Path(target).write_bytes(header + body + rest)


def _load(path) -> tuple[dict, bytes]:
    data = Path(path).read_bytes()
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    at = 20 + length
    binary = data[at + 8:at + 8 + struct.unpack_from("<I", data, at)[0]] if at + 8 <= len(data) else b""
    return doc, binary


def _painted_images(doc: dict) -> dict[str, int]:
    """The image behind each painted role of a one-material model: {"colour": i, "orm": j}."""
    materials = doc.get("materials", [])
    if len(materials) != 1:
        raise GlbError(f"a new skin needs a model with one material, this one has {len(materials)}")
    pbr = materials[0].get("pbrMetallicRoughness", {})
    found = {}
    for role, key in (("colour", "baseColorTexture"), ("orm", "metallicRoughnessTexture")):
        if key in pbr:
            texture = doc["textures"][pbr[key]["index"]]
            source = texture.get("source", texture.get("extensions", {}).get("EXT_texture_webp", {}).get("source"))
            if source is not None:
                found[role] = source
    if "colour" not in found:
        raise GlbError("the model has no colour texture to repaint")
    return found


def painted_textures(path) -> dict[str, dict]:
    """{"colour"|"orm": {"mime", "width", "height"}} of a model's paint."""
    doc, binary = _load(path)
    out = {}
    for role, index in _painted_images(doc).items():
        image = doc["images"][index]
        view = doc["bufferViews"][image["bufferView"]]
        data = binary[view.get("byteOffset", 0):view.get("byteOffset", 0) + view["byteLength"]]
        width, height = _image_size(data)
        out[role] = {"mime": image.get("mimeType"), "width": width, "height": height}
    return out


def repaint(source, target, images: dict) -> None:
    """Copy a GLB with its paint replaced by `images` ({"colour"|"orm": file of the same format}).
    Everything else — mesh, UVs, normal map, skin and motions — is carried over byte for byte."""
    doc, binary = _load(source)
    roles = _painted_images(doc)
    new = {doc["images"][roles[role]]["bufferView"]: Path(path).read_bytes()
           for role, path in images.items() if role in roles}
    parts, offset = [], 0
    for index, view in enumerate(doc.get("bufferViews", [])):
        start = view.get("byteOffset", 0)
        data = new.get(index, binary[start:start + view["byteLength"]])
        padding = -offset % 4
        parts.append(b"\0" * padding + data)
        view.update(byteOffset=offset + padding, byteLength=len(data))
        offset += padding + len(data)
    binary = b"".join(parts)
    binary += b"\0" * (-len(binary) % 4)
    doc["buffers"][0]["byteLength"] = len(binary)
    body = json.dumps(doc, separators=(",", ":")).encode()
    body += b" " * (-len(body) % 4)
    Path(target).write_bytes(
        struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(body) + 8 + len(binary))
        + struct.pack("<I4s", len(body), b"JSON") + body
        + struct.pack("<I4s", len(binary), b"BIN\0") + binary)
