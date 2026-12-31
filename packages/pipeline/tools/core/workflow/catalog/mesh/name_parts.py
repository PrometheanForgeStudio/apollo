"""Give a model's parts their names: the `mesh.name-parts` node."""

from __future__ import annotations

import json
import struct
from pathlib import Path

from tools.core.pipeline import RunState
from tools.core.providers import StageContext, StageOutput
from tools.core.workflow.catalog.shared import RIGGED
from tools.core.workflow.node_type import NodeType


TYPE = "mesh.name-parts"


def names_in(said: str) -> list[str]:
    """A JSON list of names, wherever it is in the reply, or else one name a line."""
    try:
        found = json.loads(said[said.index("["):said.rindex("]") + 1])
    except ValueError:
        found = said.splitlines()
    return [" ".join(str(name).split())[:60] for name in found if str(name).strip()]


def rename(data: bytes, names: list[str]) -> tuple[bytes, dict[str, str]]:
    """The GLB with `part_1`, `part_2`, … renamed, in order. Only its JSON changes."""
    if data[:4] != b"glTF":
        raise ValueError("the model is not a GLB file")
    length = struct.unpack_from("<I", data, 12)[0]
    doc, rest = json.loads(data[20:20 + length]), data[20 + length:]
    parts = sorted((n for n in doc.get("nodes", []) if str(n.get("name", "")).startswith("part_")
                    and n["name"][5:].isdigit()), key=lambda n: int(n["name"][5:]))
    if not parts:
        raise ValueError("the model has no parts called part_1, part_2, …: split it first")
    if len(names) != len(parts):
        raise ValueError(f"the model has {len(parts)} parts and {len(names)} names were given")
    taken: set[str] = set()
    changed = {}
    for node, name in zip(parts, names):
        unique, n = name, 2
        while unique in taken:
            unique, n = f"{name} {n}", n + 1
        taken.add(unique)
        changed[node["name"]] = unique
        node["name"] = unique
        if "mesh" in node:
            doc["meshes"][node["mesh"]]["name"] = unique
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    head = struct.pack("<4sIII4s", b"glTF", 2, 20 + len(text) + len(rest), len(text), b"JSON")
    return head + text + rest, changed


def write(state: RunState, ctx: StageContext) -> StageOutput:
    made, changed = rename(Path(ctx.inputs["mesh"]).read_bytes(), names_in(str(ctx.params.get("names") or "")))
    out, report = ctx.work_dir / "model.glb", ctx.work_dir / "names.json"
    out.write_bytes(made)
    report.write_text(json.dumps(changed, indent=2), encoding="utf-8")
    return StageOutput({"mesh": out, "report": report}, kinds={"mesh": "mesh.glb", "report": "report.json"})


NODE = NodeType(
    inputs={"mesh": "mesh"},
    outputs=RIGGED,
    params={"names": str},
    defaults={"names": ""},
    lines=("names",),
    title="Name the parts",
    marks="processed",
    builtin=write,
    gates=("none", "before", "after"),
)
