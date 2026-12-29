"""Custom node packs: folders of Python files whose classes are workflow nodes, shaped like ComfyUI's.

A pack is read without running it: `INPUT_TYPES`, `RETURN_TYPES` and the other class attributes have
to be literals. Its code runs in `worker.py`, in a process of its own, and only after a person
approved these exact files (their hash). Packs are looked for in `~/apollo/nodes/` (or
`APOLLO_NODES`) and in the project's `apollo/nodes/`.

This package is the engine, not the game studio: it knows nothing of games, engines or assets, so
that another app can be built on it.
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from tools.core.licensing import LicenceRecord

_PACK = re.compile(r"^[a-z0-9][a-z0-9_-]{0,40}$")
_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")
# Types that are files, so they can pass between stages and be kept in a version. Every other
# upper-case type lives in the worker's memory only.
FILE_TYPES = {"IMAGE": "image", "MASK": "mask", "MESH": "mesh", "AUDIO": "audio", "VIDEO": "video"}
_WIDGETS = {"INT": int, "FLOAT": float, "STRING": str, "BOOLEAN": bool}
_ATTRIBUTES = ("INPUT_TYPES", "RETURN_TYPES", "RETURN_NAMES", "CATEGORY", "TITLE", "FUNCTION")
SIZE_LIMIT = 5_000_000


@dataclass
class Node:
    name: str
    module: str
    function: str = "run"
    title: str = ""
    category: str = ""
    inputs: dict[str, str] = field(default_factory=dict)        # connected: port -> type
    optional: tuple[str, ...] = ()
    outputs: list[tuple[str, str]] = field(default_factory=list)  # (port, type)
    params: dict[str, type] = field(default_factory=dict)       # widgets
    defaults: dict[str, object] = field(default_factory=dict)
    choices: dict[str, tuple] = field(default_factory=dict)
    limits: dict[str, tuple] = field(default_factory=dict)      # name -> (min, max)
    lines: tuple[str, ...] = ()


@dataclass
class Pack:
    name: str
    path: Path
    hash: str = ""
    files: list[str] = field(default_factory=list)
    nodes: dict[str, Node] = field(default_factory=dict)
    licence: dict = field(default_factory=dict)
    problem: str = ""


PACKS: dict[str, Pack] = {}


def folders(project: Path | None) -> list[Path]:
    override = os.environ.get("APOLLO_NODES")
    found = [Path(override).expanduser() if override else Path.home() / "apollo" / "nodes"]
    if project:
        found.append(project / "apollo" / "nodes")
    return found


def files_of(folder: Path) -> list[tuple[str, bytes]]:
    """Every file of a pack with its content. Raises ValueError for one that cannot be approved."""
    found, size = [], 0
    for path in sorted(folder.rglob("*")):
        relative = path.relative_to(folder)
        if "__pycache__" in relative.parts or relative.name == ".DS_Store":
            continue
        if path.is_symlink():
            raise ValueError(f"{relative.as_posix()} is a link; a pack holds its own files")
        if path.is_dir():
            continue
        size += path.stat().st_size
        if size > SIZE_LIMIT:
            raise ValueError(f"a pack is at most {SIZE_LIMIT // 1_000_000} MB")
        found.append((relative.as_posix(), path.read_bytes()))
    return found


def digest(files: list[tuple[str, bytes]]) -> str:
    total = hashlib.sha256()
    for name, content in files:
        total.update(name.encode() + b"\0" + str(len(content)).encode() + b"\0" + content)
    return total.hexdigest()


def _is_node(node: ast.ClassDef) -> bool:
    return any(isinstance(b, ast.Attribute) and b.attr == "Node" and isinstance(b.value, ast.Name)
               and b.value.id == "apollo" for b in node.bases)


def _attributes(cls: ast.ClassDef) -> dict:
    found = {}
    for statement in cls.body:
        if isinstance(statement, ast.Assign) and len(statement.targets) == 1:
            target = statement.targets[0]
            if isinstance(target, ast.Name) and target.id in _ATTRIBUTES:
                try:
                    found[target.id] = ast.literal_eval(statement.value)
                except ValueError:
                    raise ValueError(f"{cls.name}.{target.id} must be written out, not computed") from None
        elif isinstance(statement, ast.FunctionDef) and statement.name in _ATTRIBUTES:
            raise ValueError(f"{cls.name}.{statement.name} must be a value, not a method")
    return found


def _input(node: Node, name: str, spec: object, optional: bool) -> None:
    where = f"{node.name}: input {name}"
    if not isinstance(name, str) or not _NAME.match(name) or name in node.inputs or name in node.params:
        raise ValueError(f"{where}: not a name, or used twice")
    if not isinstance(spec, (tuple, list)) or not spec:
        raise ValueError(f'{where}: write it as ("TYPE",) or ("TYPE", {{options}})')
    kind, options = spec[0], spec[1] if len(spec) > 1 else {}
    if not isinstance(options, dict):
        raise ValueError(f"{where}: options must be a dict")
    if isinstance(kind, (list, tuple)):     # a fixed list, as ComfyUI writes a combo
        if not kind or not all(isinstance(c, str) for c in kind):
            raise ValueError(f"{where}: choices must be text")
        node.params[name], node.choices[name] = str, tuple(kind)
        node.defaults[name] = options.get("default", kind[0])
        return
    if not isinstance(kind, str) or not _NAME.match(kind):
        raise ValueError(f"{where}: {kind!r} is not a type")
    if kind in _WIDGETS:
        node.params[name] = _WIDGETS[kind]
        node.defaults[name] = options.get("default", {"INT": 0, "FLOAT": 0.0, "STRING": "", "BOOLEAN": False}[kind])
        if "min" in options or "max" in options:
            node.limits[name] = (options.get("min"), options.get("max"))
        if options.get("multiline"):
            node.lines += (name,)
        return
    node.inputs[name] = FILE_TYPES.get(kind, kind.upper())
    if optional:
        node.optional += (name,)


def _node(cls: ast.ClassDef, module: str) -> Node:
    said = _attributes(cls)
    node = Node(cls.name, module, str(said.get("FUNCTION") or "run"), str(said.get("TITLE") or cls.name),
                str(said.get("CATEGORY") or ""))
    inputs = said.get("INPUT_TYPES") or {}
    if not isinstance(inputs, dict) or set(inputs) - {"required", "optional"}:
        raise ValueError(f"{cls.name}: INPUT_TYPES holds 'required' and 'optional'")
    for group in ("required", "optional"):
        for name, spec in (inputs.get(group) or {}).items():
            _input(node, name, spec, group == "optional")
    made = said.get("RETURN_TYPES") or ()
    names = said.get("RETURN_NAMES")
    if not isinstance(made, (tuple, list)) or not all(isinstance(t, str) and _NAME.match(t) for t in made):
        raise ValueError(f'{cls.name}: RETURN_TYPES is a tuple of types, such as ("IMAGE",)')
    if names is None:
        names = []
        for kind in made:
            base, n = kind.lower(), 2
            name = base
            while name in names:
                name, n = f"{base}_{n}", n + 1
            names.append(name)
    if len(names) != len(made) or len(set(names)) != len(names) \
            or not all(isinstance(n, str) and _NAME.match(n) for n in names):
        raise ValueError(f"{cls.name}: RETURN_NAMES needs one different name for each output")
    node.outputs = [(name, FILE_TYPES.get(kind, kind.upper())) for name, kind in zip(names, made)]
    return node


def _licence(name: str, files: dict[str, bytes]) -> dict:
    """What the pack says of itself in `pack.json`. Nothing said, or said badly, is `unknown`."""
    unknown = LicenceRecord(f"Node pack {name}", "unknown")
    try:
        said = json.loads(files["pack.json"])
        return LicenceRecord(f"Node pack {name}", str(said["licence"]), source_url=said.get("source_url"),
                             verified_on=said.get("verified_on"), notes=said.get("licence_note")).to_dict()
    except (KeyError, ValueError, TypeError, AttributeError):
        return unknown.to_dict()


def read(folder: Path) -> Pack:
    """A pack as its files stand now. What is wrong with it is in `problem`; nothing is run."""
    pack = Pack(folder.name, folder)
    try:
        if not _PACK.match(folder.name):
            raise ValueError("a pack's folder is named with a-z, 0-9, _ and -")
        files = files_of(folder)
        pack.hash, pack.files = digest(files), [name for name, _ in files]
        pack.licence = _licence(pack.name, dict(files))
        for name, content in files:
            if "/" in name or not name.endswith(".py"):
                continue
            tree = ast.parse(content, name)
            for cls in (s for s in tree.body if isinstance(s, ast.ClassDef) and _is_node(s)):
                if cls.name in pack.nodes:
                    raise ValueError(f"two nodes are called {cls.name}")
                pack.nodes[cls.name] = _node(cls, name[:-3])
        if not pack.nodes:
            raise ValueError("no class here is an apollo.Node")
    except (OSError, ValueError, SyntaxError, RecursionError) as e:
        pack.problem, pack.nodes = str(e), {}
    return pack


def scan(project: Path | None) -> list[Pack]:
    found: dict[str, Pack] = {}
    for folder in folders(project):
        for path in sorted(folder.iterdir()) if folder.is_dir() else []:
            if not path.is_dir() or path.name.startswith((".", "_")):
                continue
            if path.name in found:
                # The person's own pack keeps the name, so a project cannot stand in for it.
                continue
            found[path.name] = read(path)
    return list(found.values())


# --- approval --------------------------------------------------------------------------------

def approvals_path() -> Path:
    override = os.environ.get("APOLLO_NODE_APPROVALS")
    return Path(override).expanduser() if override else Path.home() / "apollo" / "node-approvals.json"


def _approvals() -> dict:
    try:
        data = json.loads(approvals_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}          # unreadable means nobody has approved
    return data if isinstance(data, dict) else {}


def _save(data: dict) -> None:
    path = approvals_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".tmp")
    part.write_text(json.dumps(data, indent=2), encoding="utf-8")
    part.replace(path)


def approved(pack: Pack) -> bool:
    record = _approvals().get(str(pack.path.resolve()))
    return isinstance(record, dict) and bool(pack.hash) and record.get("hash") == pack.hash


def approve(pack: Pack, seen: str) -> None:
    """Record that a person approved the files with the hash they were shown."""
    if pack.problem:
        raise ValueError(f"{pack.name} cannot run: {pack.problem}")
    if seen != pack.hash:
        raise ValueError(f"{pack.name} changed since you looked at it; look again")
    record = {"hash": pack.hash, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    _save({**_approvals(), str(pack.path.resolve()): record})


def revoke(pack: Pack) -> None:
    data = _approvals()
    if data.pop(str(pack.path.resolve()), None) is not None:
        _save(data)


def describe(pack: Pack) -> dict:
    return {"name": pack.name, "path": str(pack.path), "hash": pack.hash, "files": pack.files,
            "nodes": sorted(pack.nodes), "licence": pack.licence.get("classification", "unknown"),
            "approved": approved(pack), "problem": pack.problem}


def load(project: Path | None) -> None:
    """Find the packs. Listing them runs none of their code."""
    PACKS.clear()
    PACKS.update({p.name: p for p in scan(project)})
