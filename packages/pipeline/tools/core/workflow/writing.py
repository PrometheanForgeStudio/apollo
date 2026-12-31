"""A built-in pipeline written down as a workflow."""

from __future__ import annotations

from pathlib import Path

from tools.core.pipeline import Pipeline, PlanError, Stage
from tools.core.providers.importer import MODELS
from tools.core.workflow.registry import NODE_TYPES
from tools.core.workflow.compiler import DECLARED, main_file, compile_workflow
from tools.core.workflow.node_type import ENGINE_EXPORT
from tools.core.workflow.schema import RESERVED, SCHEMA, check_data


def _type_of(stage: Stage, stages: list[Stage]) -> str | None:
    if stage.builtin:
        if hasattr(stage.builtin, "part"):
            return "version.part"
        # Two node types can be the same step, told apart by a setting one of them fixes.
        found = [(name, kind) for name, kind in NODE_TYPES.items() if kind.builtin is stage.builtin]
        fixed = [
            name for name, kind in found if kind.fixed and all(stage.params.get(k) == v for k, v in kind.fixed.items())
        ]
        return next(iter(fixed or [name for name, kind in found if not kind.fixed]), None)
    if stage.capability == "source.import":
        if stage.params.get("made_in_apollo"):
            return "file.mask"
        if any(s.capability == "audio.process" and f"{stage.id}:source" in s.inputs.values() for s in stages):
            return "file.audio"
        mesh = Path(str(stage.params.get("path") or "")).suffix.lower() in (*MODELS, "")
        return "file.mesh" if mesh else "file.picture"
    found = [name for name, kind in NODE_TYPES.items() if kind.capability == stage.capability]
    return next((n for n in found if NODE_TYPES[n].provider == stage.provider), found[0] if found else None)


def export(pipeline: Pipeline, params: dict) -> dict:
    """The workflow that builds what `pipeline` builds with `params`. Raises PlanError when a stage
    has no node type yet: a graph with a stage left out would not be the same pipeline."""
    given = dict(params)
    params = dict(params)
    try:
        stages = pipeline.build(params)
    except (ValueError, TypeError, KeyError) as e:
        raise PlanError(str(e.args[0]) if e.args else str(e)) from None
    # Only the engine tail becomes `engine.export`. Its package step names the mesh it packs; a pipeline
    # with a package step of its own has no node type for it.
    tail = {s.id: s for s in stages if s.id in ("engine-import", "engine-check", "package")}
    if "package" not in tail or "main" not in tail["package"].params:
        tail = {}
    nodes: list[dict] = []
    edges: list[dict] = []
    ports: dict[str, tuple[str, str]] = {}  # "<stage>:<artifact>" -> (node, port)
    missing: list[str] = []
    inputs: dict[str, dict] = {}

    titles = {
        "prompt": "Description",
        "path": "File",
        "licence": "Licence",
        "licence_note": "Licence note",
        "model_id": "Model id",
        "version": "Version",
        "script": "Blender script",
        "finishes": "Finishes (JSON)",
        "motions": "Motions",
    }

    def ask(stage: Stage, name: str, value: object, key: str | None = None) -> dict:
        """Declare an input that defaults to what was written, and refer to it."""
        spec = {"title": titles[name], "default": value}
        key = key or name
        if key == name and inputs.get(key, spec)["default"] != value:
            key = f"{stage.id}-{name}".replace(".", "-")
        inputs.setdefault(key, spec)
        return {"input": key}

    def connect(target: str, port: str, ref: str, stage_id: str) -> None:
        if ref not in ports:
            if ref.split(":", 1)[0] not in missing:  # already named if it is
                missing.append(f"{stage_id} (its {port} comes from {ref})")
            return
        source, out = ports[ref]
        edges.append(
            {
                "id": f"{source}-{target}-{port}",
                "source": source,
                "sourcePort": out,
                "target": target,
                "targetPort": port,
            }
        )

    for stage in stages:
        if stage.id in tail:
            continue
        name = _type_of(stage, stages)
        if name is None or (
            stage.id in RESERVED
            and stage.id not in ("package", "engine-import", "engine-check")
            and NODE_TYPES[name].own_id != stage.id
        ):
            missing.append(stage.id)
            continue
        kind = NODE_TYPES[name]
        node: dict = {"id": stage.id, "type": name}
        title = stage.title
        if kind.capability and stage.provider != kind.provider:
            node["provider"] = stage.provider
        values = {k: v for k, v in stage.params.items() if v is not None and k not in kind.fixed}
        extra = sorted(set(values) - set(kind.params))
        if extra:
            missing.append(f"{stage.id} (params {', '.join(extra)})")
        # A seed or a name nobody gave is each run's own, as in the built-in pipeline.
        if "seed" not in given and "seed" in values and params.get("seed") is not None:
            offset = values.pop("seed") - int(params["seed"])
            if offset:
                values["seed_offset"] = offset
        if "name" not in given:
            values.pop("name", None)
        if "seed" in kind.params and stage.params.get("seed") is None:
            values["seed"] = None
        if kind.written:
            values, title = kind.written(values, title)
        if title != kind.title:
            node["title"] = title
        # What another run would give another of: a model, a version of the asset, what to do to it.
        for k in ("model_id", "version", "script", "finishes", "motions"):
            if values.get(k):
                values[k] = ask(stage, k, values[k])
        if values.get("prompt"):
            values["prompt"] = ask(stage, "prompt", values["prompt"])
        if values.get("path") and not kind.own_file:  # a mask belongs to one picture
            values["path"] = ask(stage, "path", values["path"])
            key = values["path"]["input"]
            for k in DECLARED:  # one licence for each file asked for
                if k in values:
                    values[k] = ask(stage, k, values[k], key.removesuffix("path") + k)
        if values:
            node["params"] = values
        if stage.approval:
            node["approval"] = stage.approval
        nodes.append(node)
        for port, ref in stage.inputs.items():
            connect(stage.id, port, ref, stage.id)
        for port, (_, artifact) in kind.outputs.items():
            ports[f"{stage.id}:{artifact}"] = (stage.id, port)
    if "package" in tail:
        node = {"id": "package", "type": ENGINE_EXPORT}
        if tail["package"].approval:
            node["approval"] = tail["package"].approval
        nodes.append(node)
        connect("package", "mesh", tail["package"].params["main"], "package")
        for port, ref in tail["package"].inputs.items():
            connect("package", port, ref, "package")
    if missing:
        raise PlanError(f"cannot write {pipeline.id} as a workflow yet: no node type for {', '.join(missing)}")
    for i, node in enumerate(nodes):
        node["position"] = {"x": 330 * i, "y": 0}
    data = {
        "schema": SCHEMA,
        "id": pipeline.id,
        "version": 1,
        "label": pipeline.title,
        **({"inputs": inputs} if inputs else {}),
        "nodes": nodes,
        "edges": edges,
    }
    checked, wires, order = check_data(data)
    main = pipeline.main_artifact
    if pipeline.follow_validate:  # as the run does: the model that was checked
        main = next((s.inputs["mesh"] for s in stages if s.id == "validate"), main)
    if main in ports and main_file(data, checked, wires, order, {n: n for n in checked}) != main:
        data["main"] = ":".join(ports[main])
    compile_workflow(data)  # what is written must be readable
    return data
