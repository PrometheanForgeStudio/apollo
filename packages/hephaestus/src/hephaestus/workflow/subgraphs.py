"""Subgraphs: a set of nodes used as one node, and taken apart again before anything runs.

`subgraphs` names each one: its `nodes` and `edges`, the `inputs` and `outputs` it shows (each
points at ports inside) and the `settings` it shows (each at a setting inside). A node of type
`subgraph.<name>` uses it. Its nodes keep their own ids, so that packing nodes into a subgraph
changes nothing of how they run; where an id is taken, it is `<that node>.<id>`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from hephaestus.pipeline import PlanError
from hephaestus.workflow.registry import NODE_TYPES


PREFIX = "subgraph."
_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{0,54}$")
_DEFINITION = ("title", "nodes", "edges", "inputs", "outputs", "settings", "groups")
_INSTANCE = ("id", "type", "title", "params", "position", "mode")


@dataclass
class Flat:
    """A workflow without subgraphs, and where each of its nodes was written."""

    data: dict
    written: dict[str, dict] = field(default_factory=dict)  # flat id -> the node as written
    members: dict[str, list[str]] = field(default_factory=dict)  # a subgraph node -> its flat ids


def is_instance(node: object) -> bool:
    return isinstance(node, dict) and str(node.get("type") or "").startswith(PREFIX)


def every_node(data: dict) -> list[dict]:
    """Each node as written: the graph's own, and those of every subgraph."""
    subgraphs = data.get("subgraphs") or {}
    return [
        node
        for scope in (data, *subgraphs.values())
        for node in scope.get("nodes") or []
        if not is_instance(node)
    ]


class _Scope:
    """One level of the graph: the workflow, or one use of a subgraph."""

    def __init__(self, flattener: "_Flattener", nodes: list, edges: list, mute: bool, ids: dict[str, str]):
        self.flattener = flattener
        self.edges = [e for e in edges if isinstance(e, dict)]
        self.plain: dict[str, str] = {}  # id here -> flat id
        self.inner: dict[str, tuple] = {}  # id of a subgraph node here -> (node, definition, scope)
        for node in nodes:
            nid = node.get("id") if isinstance(node, dict) else None
            if is_instance(node):
                flattener.instance(self, node, ids.get(nid, nid), mute)
            else:
                flat = ids.get(nid, nid)
                self.plain[nid] = flat
                flattener.node(node, flat, mute)

    def sources(self, node: str, port: str, seen: frozenset = frozenset()) -> tuple | None:
        """The flat (node, port) that an output here comes from."""
        if node in self.plain:
            return self.plain[node], port
        if node not in self.inner:
            return node, port  # no such node: the check of the flat graph says so
        written, definition, scope = self.inner[node]
        out = next((o for o in definition.get("outputs") or [] if o.get("name") == port), None)
        if out is None or node in seen:
            return node, port
        if written.get("mode") != "bypass":
            return scope.sources(out.get("node"), out.get("port"), seen | {node})
        # Bypassed: what was connected to the first input of the type this output gives.
        wanted = scope.type_of(out.get("node"), out.get("port"))
        for given in definition.get("inputs") or []:
            takes = [scope.takes(t.get("node"), t.get("port")) for t in given.get("to") or []]
            edge = next((e for e in self.edges if e.get("target") == node and e.get("targetPort") == given["name"]), None)
            if edge and any(wanted in (kind or "").split("|") for kind in takes):
                return self.sources(edge.get("source"), edge.get("sourcePort"), seen | {node})
        return None

    def targets(self, node: str, port: str) -> list[tuple]:
        """The flat (node, port)s that an input here leads to."""
        if node in self.plain:
            return [(self.plain[node], port)]
        if node not in self.inner:
            return [(node, port)]
        written, definition, scope = self.inner[node]
        given = next((i for i in definition.get("inputs") or [] if i.get("name") == port), None)
        if given is None:
            return [(node, port)]
        if written.get("mode") == "bypass":
            return []
        return [found for to in given.get("to") or [] for found in scope.targets(to.get("node"), to.get("port"))]

    def _kind(self, node: str):
        flat = self.plain.get(node)
        return flat, self.flattener.kinds.get(flat) if flat else None

    def type_of(self, node: str, port: str) -> str | None:
        if node in self.inner:
            _, definition, scope = self.inner[node]
            out = next((o for o in definition.get("outputs") or [] if o.get("name") == port), {})
            return scope.type_of(out.get("node"), out.get("port"))
        kind = self._kind(node)[1]
        return kind.outputs.get(port, (None,))[0] if kind else None

    def takes(self, node: str, port: str) -> str | None:
        if node in self.inner:
            _, definition, scope = self.inner[node]
            given = next((i for i in definition.get("inputs") or [] if i.get("name") == port), {})
            return next((scope.takes(t.get("node"), t.get("port")) for t in given.get("to") or []), None)
        kind = self._kind(node)[1]
        return kind.takes(port) if kind else None


class _Flattener:
    def __init__(self, definitions: dict, taken: set[str]):
        self.definitions = definitions
        self.taken = taken
        self.nodes: list = []
        self.edges: list[dict] = []
        self.kinds: dict[str, object] = {}
        self.written: dict[str, dict] = {}
        self.members: dict[str, list[str]] = {}
        self.problems: list[str] = []
        self.within: list[tuple[str, str, dict]] = []  # (subgraph, its node, settings given it)

    def node(self, node: object, flat: str, mute: bool) -> None:
        if not isinstance(node, dict):
            self.nodes.append(node)
            return
        made = {**node, "id": flat} if node.get("id") != flat else dict(node)
        for _, _, given in self.within[-1:]:
            if node.get("id") in given:
                made["params"] = {**(node.get("params") or {}), **given[node["id"]]}
        kind = NODE_TYPES.get(str(node.get("type")))
        if mute and not (kind and kind.editor):
            made["mode"] = "mute"
        self.nodes.append(made)
        if kind:
            self.kinds[flat] = kind
        self.written[flat] = node
        for _, instance, _ in self.within:
            self.members[instance].append(flat)

    def instance(self, scope: _Scope, node: dict, flat: str, mute: bool) -> None:
        name = str(node["type"]).removeprefix(PREFIX)
        definition = self.definitions.get(name)
        for problem in self.wrong(node, name, definition):
            self.problems.append(f"node {flat}: {problem}")
            return
        given = self.settings(flat, node, definition)
        ids = {}
        seen = set()
        for inner in definition.get("nodes") or []:
            nid = inner.get("id") if isinstance(inner, dict) else None
            if not isinstance(nid, str):
                continue
            if nid in seen:
                self.problems.append(f"subgraph {name}: node id {nid!r} used twice")
            seen.add(nid)
            ids[nid] = nid if nid not in self.taken else f"{flat}.{nid}"
            self.taken.add(ids[nid])
        self.members[flat] = []
        self.within.append((name, flat, given))
        off = mute or node.get("mode") in ("mute", "bypass")
        inside = _Scope(self, definition.get("nodes") or [], definition.get("edges") or [], off, ids)
        self.within.pop()
        scope.inner[node["id"]] = (node, definition, inside)
        self.wire(inside)

    def wrong(self, node: dict, name: str, definition: object) -> list[str]:
        if not isinstance(definition, dict) or not _NAME.match(name):
            return [f"no subgraph {name!r}"]
        if any(used == name for used, _, _ in self.within):
            return [f"subgraph {name} contains itself"]
        if not isinstance(node.get("id"), str):
            return ["a subgraph node needs an id"]
        unknown = sorted((set(node) - set(_INSTANCE)) | (set(definition) - set(_DEFINITION)))
        if unknown:
            return [f"{', '.join(unknown)} is not supported on a subgraph"]
        if node.get("mode") not in (None, "mute", "bypass"):
            return ["mode is one of mute, bypass"]
        return []

    def settings(self, flat: str, node: dict, definition: dict) -> dict[str, dict]:
        """The values this node gives, by the node inside that takes each."""
        outer = next((g for _, _, g in self.within[-1:]), {}).get(node["id"], {})
        values = {**(node.get("params") or {}), **outer}
        shown = {s.get("name"): s for s in definition.get("settings") or []}
        given: dict[str, dict] = {}
        for name, value in values.items():
            if name not in shown:
                self.problems.append(f"node {flat}: no setting {name!r}")
                continue
            given.setdefault(shown[name].get("node"), {})[shown[name].get("param")] = value
        return given

    def wire(self, scope: _Scope) -> None:
        for edge in scope.edges:
            ends = (str(edge.get(k)) for k in ("source", "sourcePort", "target", "targetPort"))
            source, out, target, port = ends
            found = scope.sources(source, out)
            for to, into in scope.targets(target, port) if found else []:
                self.edges.append({"source": found[0], "sourcePort": found[1], "target": to, "targetPort": into})




def flatten(data: dict) -> Flat:
    """`data` with every subgraph node replaced by its nodes. Raises PlanError when it cannot be."""
    nodes = data.get("nodes") or []
    if "subgraphs" not in data and not any(is_instance(n) for n in nodes):
        return Flat(data, {n["id"]: n for n in nodes if isinstance(n, dict) and isinstance(n.get("id"), str)})
    definitions = data.get("subgraphs") or {}
    if not isinstance(definitions, dict):
        raise PlanError("subgraphs must be an object")
    taken = {n.get("id") for n in nodes if isinstance(n, dict) and isinstance(n.get("id"), str)}
    flattener = _Flattener(definitions, taken)
    top = _Scope(flattener, nodes, data.get("edges") or [], False, {})
    flattener.wire(top)
    main = data.get("main")
    if main is not None:
        nid, _, port = str(main).partition(":")
        if nid in top.inner:
            found = top.sources(nid, port)
            main = ":".join(found) if found else None
    if flattener.problems:
        raise PlanError("; ".join(dict.fromkeys(flattener.problems)))
    flat = {k: v for k, v in data.items() if k != "subgraphs"}
    flat.update(nodes=flattener.nodes, edges=flattener.edges)
    if "main" in data:
        flat["main"] = main
    return Flat(flat, flattener.written, flattener.members)
