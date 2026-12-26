"""Colour finishes for a GLB as KHR_materials_variants: the look it has stays the default and is also
the variant "Original"; each finish is a set of new base colours for named materials.

Only the JSON chunk is rewritten. The binary chunk is copied byte for byte. A new colour is the
material's baseColorFactor, so on a textured material it tints the texture.
"""

from __future__ import annotations

import copy
import json
import math
import struct
from pathlib import Path

from tools.core import glb

EXTENSION = "KHR_materials_variants"
ORIGINAL = "Original"
MAX_FINISHES = 16


def _read(path) -> tuple[dict, bytes]:
    """The JSON document and every byte after its chunk."""
    data = Path(path).read_bytes()
    if len(data) < 20:
        raise glb.GlbError("file is too small to be a GLB")
    magic, version, _, length, kind = struct.unpack_from("<IIIII", data)
    if magic != glb.GLB_MAGIC or version != 2 or kind != glb.CHUNK_JSON or 20 + length > len(data):
        raise glb.GlbError("not a binary glTF 2.0 file")
    return json.loads(data[20:20 + length]), data[20 + length:]


def list_materials(path) -> list[str]:
    """The names of a model's materials, in file order, without repeats. Unnamed ones are left out."""
    doc, _ = _read(path)
    return list(dict.fromkeys(m["name"] for m in doc.get("materials", []) if m.get("name")))


def _linear(value: float) -> float:
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def _check(finishes, names: list[str]) -> list[tuple[str, dict[str, list[float]]]]:
    if not isinstance(finishes, list) or not finishes:
        raise ValueError("give at least one finish")
    if len(finishes) > MAX_FINISHES:
        raise ValueError(f"at most {MAX_FINISHES} finishes, got {len(finishes)}")
    seen = {ORIGINAL.casefold()}
    checked = []
    for finish in finishes:
        if not isinstance(finish, dict):
            raise ValueError("each finish is an object with a name and materials")
        name = finish.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("each finish needs a name")
        name = name.strip()
        if name.casefold() in seen:
            raise ValueError(f"finish name {name!r} is taken: names are unique and {ORIGINAL!r} is reserved")
        seen.add(name.casefold())
        materials = finish.get("materials")
        if not isinstance(materials, dict) or not materials:
            raise ValueError(f"finish {name!r} changes no material")
        colours = {}
        for material, rgb in materials.items():
            if material not in names:
                existing = ", ".join(repr(n) for n in names) or "none with a name"
                raise ValueError(f"finish {name!r}: no material {material!r}; this model has: {existing}")
            if (not isinstance(rgb, (list, tuple)) or len(rgb) != 3
                    or not all(isinstance(v, (int, float)) and not isinstance(v, bool)
                               and math.isfinite(v) and 0 <= v <= 1 for v in rgb)):
                raise ValueError(f"finish {name!r}: {material!r} needs [r, g, b] numbers from 0 to 1, got {rgb!r}")
            colours[material] = [float(v) for v in rgb]
        checked.append((name, colours))
    return checked


def add_finishes(src_glb: Path, out_glb: Path, finishes: list[dict]) -> dict:
    """Write `out_glb`, a copy of `src_glb` with `finishes` as material variants.

    Each finish is {"name": str, "materials": {material name: [r, g, b] sRGB, 0 to 1}}. Materials that
    share a name all get the colour. Returns {"path", "variants", "materials_added",
    "primitives_mapped", "unused_materials"}; the last lists named materials no mesh uses.
    """
    if Path(out_glb).resolve() == Path(src_glb).resolve():
        raise ValueError("write the finishes to a new file, not over the source")
    doc, rest = _read(src_glb)
    primitives = [p for mesh in doc.get("meshes", []) for p in mesh.get("primitives", [])]
    if EXTENSION in doc.get("extensions", {}) or any(EXTENSION in p.get("extensions", {}) for p in primitives):
        raise ValueError("this model already has variants; add finishes to the model without them")
    materials = doc.get("materials", [])
    names = list(dict.fromkeys(m["name"] for m in materials if m.get("name")))
    checked = _check(finishes, names)
    originals = len(materials)
    clones: list[dict[int, int]] = []  # per finish: original material -> its new one
    for name, colours in checked:
        mapping = {}
        for index in range(originals):
            material = materials[index]
            if material.get("name") not in colours:
                continue
            clone = copy.deepcopy(material)
            clone["name"] = f"{material['name']} ({name})"
            pbr = clone.setdefault("pbrMetallicRoughness", {})
            alpha = pbr.get("baseColorFactor", [1, 1, 1, 1])[3]
            pbr["baseColorFactor"] = [round(_linear(v), 6) for v in colours[material["name"]]] + [alpha]
            mapping[index] = len(materials)
            materials.append(clone)
        clones.append(mapping)

    mapped, used = 0, set()
    for primitive in primitives:
        own = primitive.get("material")
        if not any(own in mapping for mapping in clones):
            continue
        used.add(materials[own]["name"])
        by_material: dict[int, list[int]] = {own: [0]}
        for variant, mapping in enumerate(clones, start=1):
            by_material.setdefault(mapping.get(own, own), []).append(variant)
        primitive.setdefault("extensions", {})[EXTENSION] = {
            "mappings": [{"material": m, "variants": v} for m, v in by_material.items()]}
        mapped += 1
    if not mapped:
        raise ValueError("no mesh uses the materials these finishes change")

    variants = [ORIGINAL] + [name for name, _ in checked]
    doc.setdefault("extensions", {})[EXTENSION] = {"variants": [{"name": n} for n in variants]}
    doc["extensionsUsed"] = list(dict.fromkeys([*doc.get("extensionsUsed", []), EXTENSION]))
    body = json.dumps(doc, separators=(",", ":")).encode()
    body += b" " * (-len(body) % 4)
    header = struct.pack("<IIIII", glb.GLB_MAGIC, 2, 20 + len(body) + len(rest), len(body), glb.CHUNK_JSON)
    Path(out_glb).write_bytes(header + body + rest)
    changed = {material for _, colours in checked for material in colours}
    return {"path": str(out_glb), "variants": variants, "materials_added": len(materials) - originals,
            "primitives_mapped": mapped, "unused_materials": sorted(changed - used)}
