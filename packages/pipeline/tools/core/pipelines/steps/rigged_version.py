"""The step that takes an earlier version's model to animate."""

from __future__ import annotations

from tools.core import glb
from tools.core.pipeline import RunState, StageFailed
from tools.core.pipelines.steps.versions import take
from tools.core.providers import StageContext, StageOutput


def _four_legged(old: dict) -> bool:
    """Whether a version was rigged, or animated, as a quadruped. A built-in pipeline says so in its
    parameters; a workflow in a node's `body` or `rigged`, written there or taken from an input."""
    params = old.get("params") or {}
    graph = old.get("workflow") or {}
    said = [params.get("body")]
    scopes = [graph, *(graph.get("subgraphs") or {}).values()]
    for node in (n for scope in scopes for n in scope.get("nodes", [])):
        if node.get("mode"):  # muted or bypassed: it did not run
            continue
        for name in ("body", "rigged"):
            value = (node.get("params") or {}).get(name)
            if isinstance(value, dict):  # {"input": name}: what the run gave, else the default
                given = value.get("input")
                value = params.get(given) or ((graph.get("inputs") or {}).get(given) or {}).get("default")
            said.append(value)
    return "quadruped" in said


def rigged_version(state: RunState, ctx: StageContext) -> StageOutput:
    """An earlier version's finished model, to rig it or to animate its rig."""
    version = ctx.params["version"]
    old = state.library.get_version(state.record["asset_id"], version)
    main = old.get("main_artifact")
    if old["artifacts"].get(main, {}).get("kind") != "mesh.glb":
        raise StageFailed(f"{version} has no model")
    _, files, kinds, licences = take(state, ctx, version, {"mesh": main}, ("mesh",))
    if ctx.params.get("rigged"):
        if not glb.load(files["mesh"])[0].get("skins"):
            raise StageFailed(f"{version} has no rig: rig it first (character-3d with from_version)")
        if _four_legged(old) and ctx.params["rigged"] != "quadruped":
            raise StageFailed(f"{version} stands on four legs: pass body=quadruped")
    return StageOutput(files, kinds=kinds, licences=licences, metadata={"from_version": version})
