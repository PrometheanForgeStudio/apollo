"""A workflow as a pipeline the engine runs."""

from __future__ import annotations

import json
import random

from hephaestus import nodes as nodepacks
from hephaestus.pipeline import Pipeline, PlanError, Stage
from hephaestus.workflow.registry import NODE_TYPES
from hephaestus.workflow.node_type import NodeType
from hephaestus.workflow.packs import is_file, groups
from hephaestus.workflow.schema import check_data, input_of, value_ok, input_types
from hephaestus.workflow.subgraphs import flatten
from hephaestus.workflow.valued import around, filled, split, work_out


PREFIX = "workflow-"
# What a file is declared to be. It speaks for that file, not for another given in its place.
DECLARED = {"licence": "unknown", "licence_note": ""}


def _ref(nodes: dict[str, dict], stage_of: dict[str, str], source: str, port: str) -> str:
    kind = NODE_TYPES[nodes[source]["type"]]
    artifact = kind.outputs[port][1]
    return f"{stage_of[source]}:{source}.{artifact}" if kind.pack else f"{source}:{artifact}"


def main_file(data: dict, nodes: dict, wires: dict, order: list[str], stage_of: dict[str, str]) -> str:
    """The version's main file: as named, else the mesh that is exported, else the last mesh made."""
    if data.get("main"):
        nid, port = data["main"].split(":", 1)
        if NODE_TYPES[nodes[nid]["type"]].pack and not is_file(NODE_TYPES[nodes[nid]["type"]].outputs[port][0]):
            raise PlanError(f"main {data['main']!r} is kept in memory, not a file")
        return _ref(nodes, stage_of, nid, port)
    for nid in order:
        if NODE_TYPES[nodes[nid]["type"]].expand:
            return _ref(nodes, stage_of, *wires[nid]["mesh"])
    outputs = [
        (n, port, kind)
        for n in order
        for port, (kind, _) in NODE_TYPES[nodes[n]["type"]].outputs.items()
        if port not in ("raw", "before") and (not NODE_TYPES[nodes[n]["type"]].pack or is_file(kind))
    ]
    made = [o for o in outputs if not NODE_TYPES[nodes[o[0]]["type"]].preview]
    for wanted in ("mesh", "sheet-prop", "audio", "image"):
        found = [o for o in made if o[2] == wanted]
        if found:  # the first sound or picture out of a node, the last mesh
            node, port, _ = found[-1] if wanted == "mesh" else next(o for o in found if o[0] == found[-1][0])
            return _ref(nodes, stage_of, node, port)
    if not outputs:
        raise PlanError("a workflow needs a node that makes a file")
    node, port, _ = outputs[-1]
    return _ref(nodes, stage_of, node, port)


def _feeding(wires: dict, nid: str) -> set[str]:
    """`nid` and every node it takes something from, directly or not."""
    found, look = set(), [nid]
    while look:
        nid = look.pop()
        if nid not in found:
            found.add(nid)
            look += [source for source, _ in wires[nid].values()]
    return found


def _given(params: dict, name: str, kind: type, spec: dict) -> object:
    """The value of an input for this run, recorded in `params` when it was given."""
    value = params.get(name)
    if value is None or value == "":
        if "default" in spec:
            return spec["default"]
        raise ValueError(f"give {name}" + (f" ({spec['title']})" if spec.get("title") else ""))
    if kind is str and not isinstance(value, str):
        value = json.dumps(value)  # the command line reads `42` as a number
    if not value_ok(value, kind):
        raise ValueError(f"{name} must be {kind.__name__}, not {value!r}")
    params[name] = value
    return value


def _values(data: dict, node: dict, types: dict[str, type], params: dict) -> dict:
    """A node's parameters for this run."""
    declared = data.get("inputs") or {}
    written = node.get("params") or {}
    values = {}
    for name, value in written.items():
        source = input_of(value)
        values[name] = value if source is None else _given(params, source, types[source], declared[source])
    path = input_of(written.get("path"))
    if path and values["path"] != declared[path].get("default"):
        for name, unsaid in DECLARED.items():
            source = input_of(written.get(name))
            if source is None or params.get(source) in (None, ""):
                values[name] = unsaid
    return values


def placeholders(data: dict) -> dict:
    """A stand-in for every input that has to be given, to resolve a workflow without running it."""
    data = flatten(data).data
    nodes, _, _ = check_data(data)
    stand_in = {str: "<{}>", int: 1, float: 1.0, bool: False}
    return {
        name: stand_in[kind].format(name) if kind is str else stand_in[kind]
        for name, kind in input_types(data, nodes, []).items()
        if "default" not in data["inputs"][name]
    }


def compile_workflow(data: dict, until: str | None = None) -> Pipeline:
    """The workflow as a pipeline the engine runs. `until` stops at that node: it and what feeds it."""
    flat_graph = flatten(data)
    data = flat_graph.data
    nodes, wires, order = check_data(data)
    types = input_types(data, nodes, [])
    if str(data.get("main") or "").partition(":")[0] not in nodes:  # muted or bypassed
        data = {**data, "main": None}
    if until:
        ends = [n for n in flat_graph.members.get(until, [until]) if n in nodes]
        if not ends:
            raise PlanError(f"no node {until!r}; nodes: {', '.join(order)}")
        wanted = set().union(*(_feeding(wires, n) for n in ends))
        order = [n for n in order if n in wanted]
        nodes = {n: nodes[n] for n in order}
        if str(data.get("main") or "").partition(":")[0] not in nodes:
            data = {**data, "main": None}
    every, every_order = nodes, order
    nodes, wires, order, fed = split(nodes, wires, order)
    if str(data.get("main") or "").partition(":")[0] not in nodes:  # a value is not a file
        data = {**data, "main": None}

    # With no mesh in the graph, a picture brought or cut out is what the version is made of.
    flat = not any(
        kind == "mesh"
        for n in nodes.values()
        if not NODE_TYPES[n["type"]].preview
        for kind, _ in NODE_TYPES[n["type"]].outputs.values()
    )

    grafted = {
        n for graft in order if NODE_TYPES[nodes[graft]["type"]].grafts_head for n in _feeding(wires, graft) - {graft}
    }

    def marks(nid: str, kind: NodeType) -> str | None:
        if nid in grafted and kind.marks == "processed":
            return "generated"
        if nid in grafted and any(NODE_TYPES[nodes[source]["type"]].crops_head for source, _ in wires[nid].values()):
            return "generated"
        if flat and kind.flat_is_generated:
            return "generated"
        return kind.marks

    units = groups(nodes, wires, order)
    stage_of = {nid: members[0] for members in units for nid in members}

    def check_settings(nid: str, kind: NodeType, values: dict) -> None:
        for name, value in values.items():
            if name in kind.choices and value not in kind.choices[name]:
                raise ValueError(f"node {nid}: {name} is one of {', '.join(kind.choices[name])}")
            low, high = kind.limits.get(name, (None, None))
            if (low is not None and value < low) or (high is not None and value > high):
                raise ValueError(f"node {nid}: {name} must be from {low} to {high}")

    def worker_stage(members: list[str], seed: int, params: dict, made: dict) -> Stage:
        """Custom nodes that run together, as one stage."""
        graph, inputs, packs, titles = [], {}, {}, []
        for nid in members:
            node, kind = nodes[nid], NODE_TYPES[nodes[nid]["type"]]
            approval = node.get("approval") or kind.gates[0]
            if approval != "none" and len(members) > 1:
                raise ValueError(
                    f"node {nid}: it shares values in memory with other nodes, so it cannot "
                    "wait for approval between them"
                )
            values = {**kind.defaults, **{k: v for k, v in _values(data, node, types, params).items() if v is not None}}
            written = node.get("params") or {}
            connected = filled(fed, made, nid)
            values.update(connected)
            if "seed" in kind.params and "seed" not in written and "seed" not in connected:
                values["seed"] = seed
            check_settings(nid, kind, values)
            wired = {}
            for port, (source, out) in wires[nid].items():
                if source in members:
                    outputs = list(NODE_TYPES[nodes[source]["type"]].outputs)
                    wired[port] = {"node": source, "output": outputs.index(out)}
                else:
                    name = f"{nid}.{port}"
                    inputs[name] = _ref(nodes, stage_of, source, out)
                    wired[port] = {"input": name}
            title = str(node.get("title") or kind.title)
            if kind.worker:  # Apollo's own
                module, cls = kind.worker.split(".")
                code = {"pack": kind.pack, "module": module, "class": cls, "function": "run", "builtin": True}
                if kind.configure:
                    values = kind.configure(nid, values, {}, params, title)[0]
                    code["licence"] = values.pop("licence", None)
            else:
                pack = nodepacks.PACKS[kind.pack]
                if not nodepacks.approved(pack):
                    raise ValueError(f"approve the node pack {pack.name} on the Workflows page before it runs")
                declared = pack.nodes[nodes[nid]["type"].rsplit(".", 1)[1]]
                packs[pack.name] = {"hash": pack.hash, "licence": pack.licence}
                code = {"pack": pack.name, "module": declared.module, "class": declared.name,
                        "function": declared.function}
            titles.append(title)
            graph.append(
                {
                    "id": nid,
                    **code,
                    "params": values,
                    "inputs": wired,
                    "outputs": [[port, is_file(made)] for port, (made, _) in kind.outputs.items()],
                    "kinds": {port: made for port, (made, _) in kind.outputs.items() if is_file(made)},
                }
            )
        approval = nodes[members[0]].get("approval") if len(members) == 1 else None
        # One Apollo node among them, and the whole group needs the AI environment.
        builtin = any(NODE_TYPES[nodes[nid]["type"]].worker for nid in members)
        return Stage(
            members[0],
            capability="diffusion.run" if builtin else "nodes.run",
            provider="diffusers" if builtin else "node-worker",
            inputs=inputs,
            params={"graph": graph, "packs": packs},
            marks="generated",
            approval=None if approval in (None, "none") else approval,
            title=", ".join(titles),
        )

    def build(params: dict) -> list[Stage]:
        seed = params.get("seed")
        if seed is None:
            seed = params["seed"] = random.randrange(2**31)  # recorded, so the run can be repeated
        stages: list[Stage] = []

        def own_settings(node: dict) -> dict:
            return {k: v for k, v in _values(data, node, types, params).items() if v is not None}

        made = work_out(every, every_order, fed, own_settings)
        for members in units:
            nid = members[0]
            node, kind = nodes[nid], NODE_TYPES[nodes[nid]["type"]]
            if kind.pack:
                stages.append(worker_stage(members, int(seed), params, made))
                continue
            inputs = {port: _ref(nodes, stage_of, *source) for port, source in wires[nid].items()}
            approval = node.get("approval") or kind.gates[0]
            approval = None if approval == "none" else approval
            if kind.expand:
                stages += kind.expand(approval, inputs, params)
                continue
            values = {
                **kind.defaults,
                **{k: v for k, v in _values(data, node, types, params).items() if v is not None},
                **kind.fixed,
            }
            for name, value in filled(fed, made, nid).items():
                values[name] = around(values.get(name), value) if name in kind.wirable else value
            if len(str(values.get("script") or "")) > kind.script_limit:
                raise ValueError(f"node {nid}: a script has at most {kind.script_limit} characters")
            offset = values.pop("seed_offset", 0)
            written = node.get("params") or {}
            # `"seed": null` leaves the tool its own.
            if "seed" in kind.params and not ("seed" in written and written["seed"] is None):
                values.setdefault("seed", int(seed) + offset)
            title = str(node.get("title") or kind.title)
            # What a wire gives goes where the written text says `{}`, or after it.
            wired = [name for name in kind.wirable if name in inputs]
            for name in wired:
                values[name] = around(values.get(name), "{}")
            builtin = kind.builtin
            if kind.configure:
                values, title, chosen = kind.configure(nid, values, inputs, params, title)
                builtin = chosen or builtin
            stages.append(
                Stage(
                    nid,
                    capability=kind.capability,
                    provider=node.get("provider") or kind.provider,
                    builtin=builtin,
                    inputs=inputs,
                    params=values,
                    each=node.get("each"),
                    take=dict(node.get("take") or {}),
                    wired={name: values[name] for name in wired},
                    timeout_s=kind.timeout_s,
                    marks=marks(nid, kind),
                    optional=kind.optional,
                    approval=approval,
                    title=title,
                )
            )
        return stages

    label = str(data.get("label") or data["id"])
    return Pipeline(
        PREFIX + data["id"],
        label,
        "workflow",
        f"Workflow {label}",
        [],
        build,
        main_file(data, nodes, wires, order, stage_of),
        cached=True,
    )
