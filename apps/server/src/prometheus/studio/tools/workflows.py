"""Reading, changing and running the project's workflows (`apollo.workflow/1`).

A workflow is named by `workflow_id` (a standard one) or `asset_id` (that asset's own).
"""

from typing import Any

from pydantic_ai import ModelRetry, RunContext

from hephaestus_server import workflows
from hephaestus_server.process import PipelineError
from hephaestus_server.runs import RunStore
from muse_server.agent_context import active_project, audit_call
from prometheus.studio import actions
from prometheus.studio.tools.common import refused
from prometheus.studio.tools.skills import skill_names
from prometheus.tooling import ToolContext


def _read(ctx: RunContext[ToolContext], workflow_id: str, asset_id: str) -> dict:
    if bool(workflow_id) == bool(asset_id):
        raise ModelRetry("Give workflow_id or asset_id, one of them")
    project = active_project(ctx)
    try:
        if asset_id:
            return workflows.of_asset(project, asset_id)
        return workflows.read(project, workflow_id)
    except (ValueError, PipelineError) as exc:
        raise refused(exc) from None


def _save(
    ctx: RunContext[ToolContext],
    graph: dict,
    workflow_id: str,
    asset_id: str,
    revision: str,
    new: bool = False,
) -> dict:
    project = active_project(ctx)
    try:
        if asset_id:
            saved = workflows.save_of_asset(project, asset_id, graph, revision)
        else:
            saved = workflows.save(project, workflow_id, graph, new, revision)
    except (ValueError, PipelineError) as exc:
        raise refused(exc) from None
    audit_call(ctx, "studio.workflow.save", asset_id or workflow_id)
    # Not the graph back: the agent has it. `problem` is why it would not run yet.
    return {
        "saved": asset_id or workflow_id,
        "problem": saved["problem"],
        "revision": saved["revision"],
    }


def list_workflows(ctx: RunContext[ToolContext]) -> list:
    """The project's standard workflows, which new assets start from. An asset's own workflow is
    read with read_workflow and its asset_id."""
    return workflows.listing(active_project(ctx))


def read_workflow(ctx: RunContext[ToolContext], workflow_id: str = "", asset_id: str = "") -> dict:
    """A workflow's graph (nodes, edges, inputs), why it would not run, if it would not, and the
    revision of the saved file.

    Args:
        workflow_id: A standard workflow, from list_workflows.
        asset_id: Or an asset, for its own workflow.
    """
    return _read(ctx, workflow_id, asset_id)


def workflow_node_types(ctx: RunContext[ToolContext], types: list[str] | None = None) -> dict:
    """The nodes a workflow can use. Without names, every node's title; with names, their ports
    and settings. Look here before adding a node.

    Args:
        types: Node types, like ["file.mesh"].
    """
    found = workflows.types(active_project(ctx))
    if not types:
        return {name: kind.get("title", name) for name, kind in found.items()}
    if unknown := set(types) - found.keys():
        raise ModelRetry(f"No node type {', '.join(sorted(unknown))}")
    return {name: found[name] for name in types}


def edit_workflow(
    ctx: RunContext[ToolContext],
    workflow_id: str = "",
    asset_id: str = "",
    nodes: list[dict[str, Any]] | None = None,
    remove_nodes: list[str] | None = None,
    edges: list[dict[str, str]] | None = None,
    remove_edges: list[dict[str, str]] | None = None,
    inputs: dict[str, Any] | None = None,
    label: str | None = None,
) -> dict:
    """Change part of a saved workflow and keep the rest. The open editor shows the change. Read
    the workflow first.

    Args:
        workflow_id: A standard workflow.
        asset_id: Or an asset, for its own workflow.
        nodes: Whole nodes to add, or to put in place of the node with the same id. Leave out
            `position` to keep a node where it is.
        remove_nodes: Node ids. Their edges go too.
        edges: Connections to add: source, sourcePort, target, targetPort. An input port takes one
            edge, so a new one replaces what was connected there.
        remove_edges: Connections to take away, written the same way.
        inputs: The workflow's inputs, all of them.
        label: Its name.
    """
    read = _read(ctx, workflow_id, asset_id)
    graph = read["workflow"]
    gone = set(remove_nodes or ())
    had = {node["id"]: node for node in graph.get("nodes", [])}
    if missing := gone - had.keys():
        raise ModelRetry(f"No node {', '.join(sorted(missing))}")
    for node in nodes or ():
        if not node.get("id") or not node.get("type"):
            raise ModelRetry("A node has an id and a type")
        kept = {k: v for k, v in had.get(node["id"], {}).items() if k == "position"}
        had[node["id"]] = kept | node

    def ends(edge: dict) -> tuple:
        return tuple(edge.get(k) for k in ("source", "sourcePort", "target", "targetPort"))

    cut = {ends(edge) for edge in remove_edges or ()}
    taken = {(edge.get("target"), edge.get("targetPort")) for edge in edges or ()}
    wires = [
        edge
        for edge in graph.get("edges", [])
        if ends(edge) not in cut
        and (edge.get("target"), edge.get("targetPort")) not in taken
        and not gone & {edge.get("source"), edge.get("target")}
    ]
    graph = graph | {
        "nodes": [node for node_id, node in had.items() if node_id not in gone],
        "edges": [*wires, *(edges or ())],
    }
    if inputs is not None:
        graph["inputs"] = inputs
    if label is not None:
        graph["label"] = label
    return _save(ctx, graph, workflow_id, asset_id, read["revision"])


def save_workflow(
    ctx: RunContext[ToolContext],
    graph: dict[str, Any],
    workflow_id: str = "",
    asset_id: str = "",
    new: bool = False,
    revision: str = "",
) -> dict:
    """Write a whole workflow: a new one, or over a saved one. Use edit_workflow to change part
    of one.

    Args:
        graph: `schema` ("apollo.workflow/1"), `label`, `inputs`, `nodes` and `edges`, as
            read_workflow gives them.
        workflow_id: A standard workflow: lower case letters, digits and hyphens.
        asset_id: Or an asset, to write its own workflow.
        new: Refuse to write over a saved standard workflow.
        revision: To write over a saved workflow, the revision read_workflow gave for it.
    """
    if bool(workflow_id) == bool(asset_id):
        raise ModelRetry("Give workflow_id or asset_id, one of them")
    return _save(ctx, graph, workflow_id, asset_id, revision, new)


def create_action(
    ctx: RunContext[ToolContext],
    name: str,
    title: str,
    skill: str,
    instruction: str,
    inputs: list[actions.ActionInput],
    outputs: list[actions.Output],
    replace: bool = False,
) -> dict:
    """Turn a skill into an action: a form on Quick tasks, and a workflow that can be edited,
    chained and run. Read the skill with read_skill first, and ask only for what it needs.

    Args:
        name: Lower case letters, digits and hyphens. The workflow is `action-<name>`.
        title: What the person sees.
        skill: From list_skills.
        instruction: What the agent step does with the skill and the inputs.
        inputs: What the person is asked for. A file is always required.
        outputs: What it makes. Only the first file of each kind is kept.
        replace: Write over the action of this name.
    """
    if skill not in skill_names(ctx):
        raise ModelRetry("No such skill; see list_skills")
    project = active_project(ctx)
    workflow_id = f"{actions.PREFIX}{name}"
    try:
        made = actions.graph(title, skill, instruction, inputs, outputs) | {"id": workflow_id}
        if found := workflows.problem(project, made):
            raise ModelRetry(found)
        saved = {entry["id"] for entry in workflows.listing(project)}
        over = replace and workflow_id in saved
        revision = workflows.read(project, workflow_id)["revision"] if over else ""
    except (ValueError, PipelineError) as exc:
        raise refused(exc) from None
    return _save(ctx, made, workflow_id, "", revision, new=not over)


def run_workflow(
    ctx: RunContext[ToolContext],
    asset_id: str,
    workflow_id: str = "",
    inputs: dict[str, str] | None = None,
    until: str = "",
) -> dict:
    """Run a saved workflow as a new version of an asset. Never uses remote services.

    Args:
        asset_id: The asset the version is of.
        workflow_id: A standard workflow. Leave out to run the asset's own.
        inputs: The workflow's inputs by name.
        until: Run this node and what feeds it, no more.
    """
    project = active_project(ctx)
    runs = RunStore(ctx.deps.data_dir)
    values = inputs or {}
    try:
        if workflow_id:
            run = workflows.run(runs, project, workflow_id, asset_id, values, until or None)
        else:
            run = workflows.run_of_asset(runs, project, asset_id, values, until or None)
    except (ValueError, PipelineError) as exc:
        raise refused(exc) from None
    audit_call(ctx, "studio.workflow.run", f"{asset_id} {workflow_id}".strip())
    return {"run_id": run["id"], "status": run["status"]}
