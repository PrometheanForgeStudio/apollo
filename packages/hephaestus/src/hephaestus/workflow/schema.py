"""Reading a workflow: what is wrong with it, and the nodes, wires and order when nothing is."""

from __future__ import annotations

import re

from hephaestus import profile
from hephaestus.pipeline import PlanError
from hephaestus.workflow.registry import NODE_TYPES
from hephaestus.workflow.modes import MODES, fits, made_type, mode_of, running, taken_type
from hephaestus.workflow.subgraphs import flatten


SCHEMA = profile.schema("workflow")

_ID = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,63}$")
_WORKFLOW_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,54}$")
# Stage ids the engine or the package step give a meaning of their own.
RESERVED = ("request", "engine-import", "engine-check", "package", "web", "lods")
_INPUT_NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
# Run parameters that mean something of their own.
TAKEN = ("engine", "name", "seed", "change_version")


def value_ok(value: object, kind: type) -> bool:
    if value is None:
        return True
    if kind is bool or isinstance(value, bool):
        return kind is bool and isinstance(value, bool)
    if kind is float:
        return isinstance(value, (int, float))
    return isinstance(value, kind)


def input_of(value: object) -> str | None:
    """The input a parameter takes its value from, if it does."""
    if isinstance(value, dict) and set(value) == {"input"} and isinstance(value["input"], str):
        return value["input"]
    return None


def _only(data: dict, known: tuple[str, ...], what: str, problems: list[str]) -> None:
    unknown = sorted(set(data) - set(known))
    if unknown:
        problems.append(f"{what}: {', '.join(unknown)} is not supported")


def _nodes(data: dict, problems: list[str]) -> dict[str, dict]:
    wired = {(str(e.get("target")), str(e.get("targetPort"))) for e in data.get("edges") or [] if isinstance(e, dict)}
    nodes: dict[str, dict] = {}
    exports = checks = 0
    for node in data.get("nodes") or []:
        if not isinstance(node, dict) or not _ID.match(str(node.get("id") or "")):
            problems.append(f"a node needs an id of a-z, 0-9, _ . - (got {node!r:.60})")
            continue
        nid = node["id"]
        _only(node, ("id", "type", "title", "provider", "params", "position", "approval", "mode", "each", "take"), f"node {nid}", problems)
        kind = NODE_TYPES.get(str(node.get("type")))
        if kind is None:
            problems.append(f"node {nid}: no node type {node.get('type')!r}; known: {', '.join(NODE_TYPES)}")
            continue
        if node.get("mode") not in (None, *MODES):
            problems.append(f"node {nid}: mode is one of {', '.join(MODES)}")
        elif node.get("mode") and kind.editor:
            problems.append(f"node {nid}: a {node['type']} node has no mode")
        each = node.get("each")
        if each is not None:
            if not kind.capability or kind.pack or kind.expand:
                problems.append(f"node {nid}: a {node['type']} node cannot run once for each item")
            elif not isinstance(each, str) or not kind.takes(each) or each in kind.params and each not in kind.wirable:
                problems.append(f"node {nid}: each names one of its inputs, not {each!r}")
            elif (nid, each) not in wired:
                problems.append(f"node {nid}: connect a list to {each}, which it runs over")
        take = node.get("take")
        if take is not None:
            if not kind.capability or kind.pack or kind.expand:
                problems.append(f"node {nid}: a {node['type']} node cannot take one item of a list")
            elif not isinstance(take, dict) or not all(
                    kind.takes(p) and p != each and type(n) is int and 1 <= n <= 256 for p, n in take.items()):
                problems.append(f"node {nid}: take gives an input the number of an item, from 1")
            else:
                problems += [f"node {nid}: connect a list to {p}, which it takes an item from"
                             for p in take if (nid, p) not in wired]
        off = mode_of(node)
        export = kind.slot == "export"
        exports += export and not off
        checks += kind.slot == "check" and not off
        if nid in nodes:
            problems.append(f"node id {nid!r} used twice")
        if (
            nid in RESERVED
            and not (export and nid == "package")
            and not (kind.engine_step and nid.startswith("engine-"))
            and kind.own_id != nid
        ):
            problems.append(f"node id {nid!r} is reserved")
        nodes[nid] = node
        # Only a person approves a step of these names (`PERSON_STAGES` in the web app).
        if kind.id_pattern and not re.fullmatch(kind.id_pattern, nid):
            problems.append(f"node {nid}: {kind.id_problem}")
        if kind.stage_name and nid != kind.stage_name:
            problems.append(f"node {nid}: a {node['type']} node must be called {kind.stage_name!r}")
        approval = node.get("approval") or kind.gates[0]
        if approval not in kind.gates:
            problems.append(f"node {nid}: approval cannot be {approval!r}")
        if node.get("provider") and (kind.pack or not kind.capability):
            problems.append(f"node {nid}: {node['type']} has no provider to choose")
        params = node.get("params") or {}
        if not isinstance(params, dict):
            problems.append(f"node {nid}: params must be an object")
            continue
        _only(params, tuple(kind.params), f"node {nid}: params", problems)
        for name, value in params.items():
            if name in kind.params and input_of(value) is None and not value_ok(value, kind.params[name]):
                problems.append(f"node {nid}: {name} must be {kind.params[name].__name__}, not {value!r}")
        for name in kind.required:
            if not off and name not in kind.wirable and params.get(name) in (None, "") and (nid, name) not in wired:
                problems.append(f"node {nid}: {name} is required")
    if not nodes:
        problems.append("a workflow needs at least one node")
    if exports > 1:
        problems.append("only one export node is supported")
    if checks > 1:
        problems.append("only one check node is supported")
    return nodes


def input_types(data: dict, nodes: dict[str, dict], problems: list[str]) -> dict[str, type]:
    """What each declared input has to be: the type of the parameters that take it."""
    declared = data.get("inputs") or {}
    if not isinstance(declared, dict):
        problems.append("inputs must be an object")
        return {}
    types: dict[str, type] = {}
    for nid, node in nodes.items():
        params = node.get("params")
        for name, value in params.items() if isinstance(params, dict) else ():
            source, kind = input_of(value), NODE_TYPES[node["type"]].params.get(name)
            if source is None or kind is None:
                continue
            if source not in declared:
                problems.append(f"node {nid}: {name} takes input {source!r}, which is not declared")
            elif types.setdefault(source, kind) is not kind:
                problems.append(f"input {source!r} feeds both {types[source].__name__} and {kind.__name__}")
    for name, spec in declared.items():
        if not _INPUT_NAME.match(name) or name in TAKEN:
            problems.append(f"input {name!r}: the name must be a-z, 0-9, _ -, and not {', '.join(TAKEN)}")
        if not isinstance(spec, dict):
            problems.append(f"input {name!r} must be an object")
            continue
        _only(spec, ("title", "default"), f"input {name!r}", problems)
        if name not in types:
            problems.append(f"input {name!r} is not used by any node")
        elif not value_ok(spec.get("default"), types[name]):
            problems.append(f"input {name!r}: the default must be {types[name].__name__}")
    return types


def _wires(data: dict, nodes: dict[str, dict], problems: list[str]) -> dict[str, dict[str, tuple[str, str]]]:
    """{target: {target port: (source, source port)}}."""
    wires: dict[str, dict[str, tuple[str, str]]] = {nid: {} for nid in nodes}
    for edge in data.get("edges") or []:
        if not isinstance(edge, dict):
            problems.append(f"an edge must be an object, not {edge!r:.60}")
            continue
        _only(edge, ("id", "source", "sourcePort", "target", "targetPort", "portType"), "an edge", problems)
        ends = [str(edge.get(k)) for k in ("source", "sourcePort", "target", "targetPort")]
        source, out, target, port = ends
        name = f"edge {source}:{out} -> {target}:{port}"
        if source not in nodes or target not in nodes:
            problems.append(f"{name}: no such node")
            continue
        made = NODE_TYPES[nodes[source]["type"]].outputs.get(out)
        made = made and (made_type(nodes[source], out),)
        takes = taken_type(nodes[target], port)
        if made is None or takes is None:
            problems.append(f"{name}: no such port")
        elif not fits(made[0], takes) or (made[0] != "*" and edge.get("portType") not in (None, made[0], NODE_TYPES[nodes[source]["type"]].outputs[out][0], "*")):
            problems.append(f"{name}: {made[0]} does not fit a {takes} port")
        elif port in wires[target]:
            problems.append(f"{name}: {target}:{port} has two connections")
        else:
            wires[target][port] = (source, out)
    return wires


def _connected(nodes: dict[str, dict], wires: dict, problems: list[str]) -> None:
    """What the running nodes are still missing."""
    for source, port in (w for ports in wires.values() for w in ports.values()):
        check = NODE_TYPES[nodes[source]["type"]].check_output
        problem = check and check(source, nodes[source].get("params") or {}, port)
        if problem:
            problems.append(problem)
    for nid, node in nodes.items():
        kind = NODE_TYPES[node["type"]]
        for name in kind.required:  # what was to fill it may be muted
            if (node.get("params") or {}).get(name) in (None, "") and name not in wires[nid]:
                problems.append(f"node {nid}: {name} is required")
        for port, (source, _) in wires[nid].items():
            if NODE_TYPES[nodes[source]["type"]].value and port not in kind.params:
                problems.append(f"node {nid}: {port} is not a setting, so a value cannot go into it")
        for port in kind.inputs:
            if port not in wires[nid] and port not in kind.optional_inputs:
                problems.append(f"node {nid}: nothing is connected to {port}")
        for prefix in () if kind.optional_many else kind.many:
            if not any(p.startswith(prefix) for p in wires[nid]) and kind.fed_by not in wires[nid]:
                problems.append(f"node {nid}: nothing is connected to {prefix}*")


def _order(nodes: dict[str, dict], wires: dict, problems: list[str]) -> list[str]:
    """Every node after what feeds it, otherwise as written."""
    order: list[str] = []
    waiting = list(nodes)
    while waiting:
        ready = next((n for n in waiting if all(src in order for src, _ in wires[n].values())), None)
        if ready is None:
            problems.append(f"the connections go in a circle through {', '.join(waiting)}")
            break
        order.append(ready)
        waiting.remove(ready)
    return order


def _groups(data: dict, problems: list[str]) -> None:
    """Boxes drawn around nodes: nothing of them runs."""
    groups = data.get("groups", [])
    if not isinstance(groups, list):
        problems.append("groups must be a list")
        return
    for group in groups:
        sides = ("x", "y", "width", "height")
        if not isinstance(group, dict) or not all(isinstance(group.get(k), (int, float)) for k in sides):
            problems.append(f"a group needs x, y, width and height (got {group!r:.60})")
            continue
        _only(group, ("id", "title", *sides), "a group", problems)


def check_data(data: object) -> tuple[dict[str, dict], dict, list[str]]:
    """The nodes that run by id, their wires and order. Raises PlanError with every problem."""
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise PlanError(f"not a workflow: schema must be {SCHEMA!r}")
    problems: list[str] = []
    _only(data, ("schema", "id", "version", "label", "inputs", "nodes", "edges", "main", "groups", "subgraphs"), "workflow", problems)
    if not _WORKFLOW_ID.match(str(data.get("id") or "")):
        problems.append("id must be a-z, 0-9 and -, at most 55 characters")
    if not isinstance(data.get("nodes", []), list) or not isinstance(data.get("edges", []), list):
        raise PlanError("nodes and edges must be lists")
    data = flatten(data).data
    _groups(data, problems)
    written = _nodes(data, problems)
    input_types(data, written, problems)
    wires = _wires(data, written, problems)
    nodes, wires = running(written, wires, problems)
    if written and not nodes:
        problems.append("every node is muted or bypassed: nothing would run")
    _connected(nodes, wires, problems)
    order = _order(nodes, wires, problems) if not problems else []
    main = data.get("main")
    if main is not None and not problems:
        nid, _, port = str(main).partition(":")
        if nid not in written or port not in NODE_TYPES[written[nid]["type"]].outputs:
            problems.append(f"main {main!r} is not an output of a node")
    if problems:
        raise PlanError("; ".join(problems))
    return nodes, wires, order
