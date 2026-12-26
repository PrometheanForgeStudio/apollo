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


def _paint(value) -> dict | None:
    """A material's new look: [r, g, b], or {"color": [r, g, b], "roughness": x, "metallic": y}
    with at least one of the three. None when it is neither."""
    def number(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and 0 <= v <= 1

    given = value if isinstance(value, dict) else {"color": value}
    if not given or set(given) - {"color", "roughness", "metallic"}:
        return None
    out = {}
    for key, v in given.items():
        if key == "color":
            if not (isinstance(v, (list, tuple)) and len(v) == 3 and all(number(c) for c in v)):
                return None
            out[key] = [float(c) for c in v]
        elif number(v):
            out[key] = float(v)
        else:
            return None
    return out


def _check(finishes, names: list[str]) -> list[tuple[str, dict[str, dict]]]:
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
        for material, value in materials.items():
            if material not in names:
                existing = ", ".join(repr(n) for n in names) or "none with a name"
                raise ValueError(f"finish {name!r}: no material {material!r}; this model has: {existing}")
            colours[material] = _paint(value)
            if colours[material] is None:
                raise ValueError(f"finish {name!r}: {material!r} needs [r, g, b] numbers from 0 to 1, or an "
                                 f"object with color, roughness and metallic, got {value!r}")
        checked.append((name, colours))
    return checked


def _srgb(value: float) -> float:
    return value * 12.92 if value <= 0.0031308 else 1.055 * value ** (1 / 2.4) - 0.055


def read_finishes(path) -> list[dict]:
    """The finishes a model already has, in the shape `add_finishes` takes."""
    doc, _ = _read(path)
    names = [v.get("name", "") for v in doc.get("extensions", {}).get(EXTENSION, {}).get("variants", [])]
    materials = doc.get("materials", [])
    finishes: dict[int, dict] = {}

    def look(index: int) -> tuple:
        pbr = materials[index].get("pbrMetallicRoughness", {})
        return (pbr.get("baseColorFactor", [1, 1, 1, 1])[:3], pbr.get("roughnessFactor", 1),
                pbr.get("metallicFactor", 1))

    for mesh in doc.get("meshes", []):
        for primitive in mesh.get("primitives", []):
            own = primitive.get("material")
            for mapping in primitive.get("extensions", {}).get(EXTENSION, {}).get("mappings", []):
                if own is None or mapping["material"] == own:
                    continue
                colour, roughness, metallic = look(mapping["material"])
                rgb = [round(min(1.0, max(0.0, _srgb(c))), 4) for c in colour]
                changed = {k: v for k, v, was in (("roughness", roughness, look(own)[1]),
                                                  ("metallic", metallic, look(own)[2])) if v != was}
                for variant in mapping.get("variants", []):
                    finishes.setdefault(variant, {})[materials[own].get("name")] = (
                        {"color": rgb, **changed} if changed else rgb)
    return [{"name": names[i], "materials": m} for i, m in sorted(finishes.items()) if names[i] != ORIGINAL]


def carry_over(before: Path, after: Path) -> list[str]:
    """Put `before`'s finishes back on `after`, which a Blender export wrote without them.
    Returns what could not be carried, in words."""
    try:
        wanted = read_finishes(before)
        if not wanted or read_finishes(after):
            return []
        there = set(list_materials(after))
    except (glb.GlbError, ValueError, KeyError, IndexError):
        return []
    lost = sorted({name for f in wanted for name in f["materials"] if name not in there})
    kept = [{"name": f["name"], "materials": m} for f in wanted
            if (m := {k: v for k, v in f["materials"].items() if k in there})]
    if kept:
        out = after.with_name(f"{after.stem}-finished.glb")
        try:
            add_finishes(after, out, kept)
            out.replace(after)
        except ValueError as e:
            return [f"the finishes were not kept: {e}"]
    return [f"no material is called {name} any more, so finishes lost its colour" for name in lost]


def _write(out: Path, doc: dict, rest: bytes) -> None:
    body = json.dumps(doc, separators=(",", ":")).encode()
    body += b" " * (-len(body) % 4)
    header = struct.pack("<IIIII", glb.GLB_MAGIC, 2, 20 + len(body) + len(rest), len(body), glb.CHUNK_JSON)
    Path(out).write_bytes(header + body + rest)


def _strip(doc: dict) -> None:
    """Take the variants out, and the materials made only for them (they were added at the end)."""
    used, extra = set(), set()
    for mesh in doc.get("meshes", []):
        for primitive in mesh.get("primitives", []):
            used.add(primitive.get("material"))
            found = primitive.get("extensions", {}).pop(EXTENSION, {})
            extra |= {m["material"] for m in found.get("mappings", [])}
            if "extensions" in primitive and not primitive["extensions"]:
                del primitive["extensions"]
    materials = doc.get("materials", [])
    while materials and len(materials) - 1 in extra - used:
        materials.pop()
    doc.get("extensions", {}).pop(EXTENSION, None)
    if "extensions" in doc and not doc["extensions"]:
        del doc["extensions"]
    doc["extensionsUsed"] = [e for e in doc.get("extensionsUsed", []) if e != EXTENSION]
    if not doc["extensionsUsed"]:
        del doc["extensionsUsed"]


def variant_names(path) -> list[str]:
    doc, _ = _read(path)
    return [v.get("name", "") for v in doc.get("extensions", {}).get(EXTENSION, {}).get("variants", [])]


def only(src_glb: Path, out_glb: Path, name: str) -> None:
    """A copy showing one finish and offering no other: for viewers that know no variants."""
    doc, rest = _read(src_glb)
    names = [v.get("name", "") for v in doc.get("extensions", {}).get(EXTENSION, {}).get("variants", [])]
    if name not in names:
        raise ValueError(f"no finish {name!r}; this model has: {', '.join(names) or 'none'}")
    wanted = names.index(name)
    for mesh in doc.get("meshes", []):
        for primitive in mesh.get("primitives", []):
            for mapping in primitive.get("extensions", {}).get(EXTENSION, {}).get("mappings", []):
                if wanted in mapping.get("variants", []):
                    primitive["material"] = mapping["material"]
    _strip(doc)
    _write(out_glb, doc, rest)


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
        # The ones it has are kept; a finish of the same name is replaced.
        new = {str(f.get("name", "")).strip().casefold() for f in finishes if isinstance(f, dict)}
        finishes = [f for f in read_finishes(src_glb) if f["name"].casefold() not in new] + list(finishes)
        _strip(doc)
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
            paint = colours[material["name"]]
            if "color" in paint:
                alpha = pbr.get("baseColorFactor", [1, 1, 1, 1])[3]
                pbr["baseColorFactor"] = [round(_linear(v), 6) for v in paint["color"]] + [alpha]
            for key in ("roughness", "metallic"):
                if key in paint:
                    pbr[f"{key}Factor"] = paint[key]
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
    _write(out_glb, doc, rest)
    changed = {material for _, colours in checked for material in colours}
    return {"path": str(out_glb), "variants": variants, "materials_added": len(materials) - originals,
            "primitives_mapped": mapped, "unused_materials": sorted(changed - used)}
