"""The process custom nodes run in. It holds their values in memory from one node to the next.

Run by the `node-worker` provider as `worker.py <request.json>`, with a copy of the approved
packs. Stdlib only, and it imports nothing of Apollo's: a pack gets the `apollo` module made here.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import types
from pathlib import Path


class Node:
    """Base of every custom node. `work_dir` is an empty folder for the files this node makes."""

    work_dir: Path


def _module(pack: str, folder: Path, name: str):
    """A file of a pack, imported as part of a package so that its files can import each other."""
    package = f"apollo_pack_{pack.replace('-', '_')}"
    if package not in sys.modules:
        root = types.ModuleType(package)
        root.__path__ = [str(folder)]
        sys.modules[package] = root
    full = f"{package}.{name}"
    if full not in sys.modules:
        spec = importlib.util.spec_from_file_location(full, folder / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[full] = module
        spec.loader.exec_module(module)
    return sys.modules[full]


def run(request: dict) -> dict:
    """Run the nodes in order. Returns the files made, as `node.port` -> path under `out`."""
    api = types.ModuleType("apollo")
    api.Node = Node
    sys.modules["apollo"] = api
    sys.path += request.get("paths", [])  # what installed plugins brought; Python's own win
    out = Path(request["out"]).resolve()
    values: dict[str, list] = {}
    files: dict[str, str] = {}
    for spec in request["nodes"]:
        nid = spec["id"]
        print(f"node {nid}: {spec['class']}", flush=True)
        module = _module(spec["pack"], Path(request["packs"][spec["pack"]]), spec["module"])
        node = getattr(module, spec["class"])()
        node.work_dir = out / nid
        node.work_dir.mkdir(parents=True, exist_ok=True)
        given = dict(spec["params"])
        for port, source in spec["inputs"].items():
            given[port] = Path(source["file"]) if "file" in source else values[source["node"]][source["output"]]
        made = getattr(node, spec["function"])(**given)
        made = () if made is None else made
        if not isinstance(made, (tuple, list)) or len(made) != len(spec["outputs"]):
            raise ValueError(f"node {nid}: return a tuple of {len(spec['outputs'])}, as RETURN_TYPES says")
        values[nid] = list(made)
        for (port, is_file), value in zip(spec["outputs"], made):
            if not is_file:
                continue
            if not isinstance(value, (str, Path)):
                raise ValueError(f"node {nid}: {port} is a file; return its path, not {type(value).__name__}")
            path = Path(value).resolve()
            if not path.is_file() or not path.is_relative_to(node.work_dir):
                raise ValueError(f"node {nid}: {port} must be a file inside self.work_dir")
            files[f"{nid}.{port}"] = path.relative_to(out).as_posix()
    return files


def main(path: str) -> None:
    request = json.loads(Path(path).read_text(encoding="utf-8"))
    Path(request["result"]).write_text(json.dumps(run(request)), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
