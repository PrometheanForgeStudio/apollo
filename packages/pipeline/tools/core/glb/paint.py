"""The painted textures of a one-material model: read them, or swap them for others."""

from __future__ import annotations

import struct
from pathlib import Path

from tools.core.glb.container import GlbError, json_chunk, load
from tools.core.glb.report import image_size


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
    doc, binary = load(path)
    out = {}
    for role, index in _painted_images(doc).items():
        image = doc["images"][index]
        view = doc["bufferViews"][image["bufferView"]]
        data = binary[view.get("byteOffset", 0):view.get("byteOffset", 0) + view["byteLength"]]
        width, height = image_size(data)
        out[role] = {"mime": image.get("mimeType"), "width": width, "height": height}
    return out


def repaint(source, target, images: dict) -> None:
    """Copy a GLB with its paint replaced by `images` ({"colour"|"orm": file of the same format}).
    Everything else — mesh, UVs, normal map, skin and motions — is carried over byte for byte."""
    doc, binary = load(source)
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
    body = json_chunk(doc)
    Path(target).write_bytes(
        struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(body) + 8 + len(binary))
        + struct.pack("<I4s", len(body), b"JSON") + body
        + struct.pack("<I4s", len(binary), b"BIN\0") + binary)
