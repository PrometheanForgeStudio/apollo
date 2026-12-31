"""What does not run as written: muted and bypassed nodes, reroutes and notes.

A muted node does not run, and nor does what cannot do without it. A bypassed node does not run
either: what took one of its outputs takes what was connected to its first input of that type. A
reroute is a node that is always bypassed, and a note one that is always muted.
"""

from __future__ import annotations

from hephaestus.workflow.registry import NODE_TYPES


MODES = ("mute", "bypass")
ANY = "*"


def mode_of(node: dict) -> str | None:
    editor = NODE_TYPES[node["type"]].editor
    if editor:
        return "bypass" if editor == "reroute" else "mute"
    return node.get("mode")


def fits(made: str, takes: str) -> bool:
    return ANY in (made, takes) or made in takes.split("|")


def made_type(node: dict, port: str) -> str:
    """What an output carries: a node that runs once for each item of a list gives lists."""
    return "list" if node.get("each") else NODE_TYPES[node["type"]].outputs[port][0]


def taken_type(node: dict, port: str) -> str | None:
    """What an input takes: the port a node runs over takes a list."""
    takes = NODE_TYPES[node["type"]].takes(port)
    return "list" if takes and (node.get("each") == port or port in (node.get("take") or {})) else takes


def _source(nodes: dict, wires: dict, source: str, port: str, seen: frozenset = frozenset()) -> tuple | None:
    """The running (node, port) behind an output, or None when nothing is."""
    mode = mode_of(nodes[source])
    if not mode:
        return source, port
    if mode == "mute" or source in seen:
        return None
    wanted = made_type(nodes[source], port)
    kind = NODE_TYPES[nodes[source]["type"]]
    declared = list(kind.inputs)
    for name in sorted(wires[source], key=lambda p: (p not in declared, declared.index(p) if p in declared else 0, p)):
        found = _source(nodes, wires, *wires[source][name], seen | {source})
        if found and fits(made_type(nodes[found[0]], found[1]), wanted):
            return found
    return None


def _dangling(nodes: dict, wires: dict, source: str, seen: frozenset = frozenset()) -> bool:
    """Whether a wire comes from reroutes that nothing goes into."""
    if NODE_TYPES[nodes[source]["type"]].editor != "reroute" or source in seen:
        return False
    into = wires[source].get("in")
    return not into or _dangling(nodes, wires, into[0], seen | {source})


def running(nodes: dict[str, dict], wires: dict, problems: list[str]) -> tuple[dict, dict]:
    """The nodes that run and their wires, as if the others had never been written."""
    wires = {
        nid: {port: wire for port, wire in ports.items() if not _dangling(nodes, wires, wire[0])}
        for nid, ports in wires.items()
    }
    live = {nid: node for nid, node in nodes.items() if not mode_of(node)}
    while True:
        found: dict[str, dict] = {}
        for nid in live:
            found[nid] = {}
            for port, wire in wires[nid].items():
                source = _source(nodes, wires, *wire)
                if source and source[0] in live:
                    found[nid][port] = source
        lost = []
        for nid, node in live.items():
            kind = NODE_TYPES[node["type"]]
            gone = set(wires[nid]) - set(found[nid])
            # What was connected and no longer gives anything, and cannot be done without.
            required = any(p in kind.inputs and p not in kind.optional_inputs for p in gone)
            emptied = any(
                any(p.startswith(prefix) for p in gone)
                and not any(p.startswith(prefix) for p in found[nid])
                and kind.fed_by not in found[nid]
                for prefix in (() if kind.optional_many else kind.many)
            )
            if required or emptied:
                lost.append(nid)
        if not lost:
            break
        for nid in lost:
            del live[nid]
    for nid, ports in found.items():
        for port, (source, out) in ports.items():
            made, takes = made_type(nodes[source], out), taken_type(nodes[nid], port)
            if not fits(made, takes):
                problems.append(f"edge {source}:{out} -> {nid}:{port}: {made} does not fit a {takes} port")
    return live, found
