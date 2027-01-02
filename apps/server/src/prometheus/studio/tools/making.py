"""Changing a model itself: build scripts, finishes, the picture's detail, opening Blender."""

from typing import Any

from pydantic_ai import ModelRetry, RunContext
from pydantic_ai.tools import ToolDefinition

from hephaestus_server.process import PipelineError, run_json
from hephaestus_server.runs import RunStore
from muse_server import assets
from muse_server.agent_context import active_project, audit_call
from prometheus.studio import blender_mcp
from prometheus.studio.tools.common import picture, refused
from prometheus.tooling import ToolContext


def run_build_script(
    ctx: RunContext[ToolContext],
    asset_id: str,
    name: str,
    code: str,
    start: str = "",
    look: bool = True,
) -> list:
    """Build or change a model: your Python runs in a background Blender, and the script is kept in
    the model's own folder. Each run goes on from what the last one left. Returns what it printed,
    its `result`, the scene's size and triangles, and pictures of it (colour, then grey). A script
    that fails changes nothing. It has no network and writes only beside the model and in
    apollo/incoming/. Read the apollo-assets skill's references/blender.md first. This
    makes no version: export a GLB and import it with import_project_model.

    Args:
        asset_id: From list_assets or create_asset.
        name: What the step does, like "legs" or "darker seat".
        code: The script. bpy, bmesh, mathutils and common are imported. To get data back, set
            `result` to a dict.
        start: Leave out to go on from the last run. "new" for an empty scene; a version like
            v0002 to start from that version's model.
        look: False to skip the pictures, for a step that changes nothing to see.
    """
    try:
        out = assets.build(active_project(ctx), asset_id, name, code, start, look)
    except (ValueError, PipelineError) as exc:
        raise refused(exc) from None
    audit_call(ctx, "studio.asset.script", asset_id)
    pictures = out.pop("images")
    return [out, *(picture(p) for p in pictures)]


def open_blender(ctx: RunContext[ToolContext]) -> dict:
    """Open Blender with the Blender MCP server running, on the computer Apollo runs on. Only for
    a skill that works through your Blender MCP tools: call it when they get no answer. Does
    nothing when one is already open and serving. Otherwise use run_build_script.
    """
    if not blender_mcp.needed(ctx.deps.data_dir, ctx.deps.engine):
        raise ModelRetry("No switched-on skill needs Blender MCP: use run_build_script.")
    try:
        out = run_json(active_project(ctx), "blender-mcp", "open", timeout=120)
    except (ValueError, PipelineError) as exc:
        raise refused(exc) from None
    audit_call(ctx, "studio.blender.open", "blender")
    return out


def only_when_needed(
    ctx: RunContext[ToolContext], tool: ToolDefinition
) -> ToolDefinition | None:
    """Keeps open_blender out of the assistant's sight while no skill needs it."""
    return tool if blender_mcp.needed(ctx.deps.data_dir, ctx.deps.engine) else None


def add_finishes(
    ctx: RunContext[ToolContext], asset_id: str, version: str, finishes: list[dict[str, Any]]
) -> dict:
    """Colour and surface variants inside one model file, as a new version. No script runs. A model
    that has finishes keeps them; one of the same name is replaced.

    Args:
        asset_id: From list_assets.
        version: The version to start from.
        finishes: [{"name": "Red", "materials": {"Paint": [0.8, 0.1, 0.1]}}], colours 0 to 1.
            Instead of a colour a material may take {"color": [r, g, b], "roughness": 0.3,
            "metallic": 1.0}, each optional.
    """
    try:
        run = assets.finishes(
            RunStore(ctx.deps.data_dir), active_project(ctx), asset_id, version, finishes
        )
    except (ValueError, PipelineError) as exc:
        raise refused(exc) from None
    audit_call(ctx, "studio.asset.finishes", asset_id)
    return {"run_id": run["id"], "status": run["status"]}


def project_photo(
    ctx: RunContext[ToolContext],
    asset_id: str,
    version: str,
    azimuth: float = 0,
    elevation: float = 0,
    exclude: list[str] | None = None,
    erase_stencil: list[str] | None = None,
    facing: float | None = None,
) -> list:
    """Put the reference picture's own detail (lettering, a logo, wear) onto the model, as a new
    version. Only works when the model already matches the picture's outline closely; run the
    fidelity check first.

    Args:
        asset_id: From list_assets.
        version: Like v0001.
        azimuth: Degrees round the model the picture was taken from; 0 is the front.
        elevation: Degrees above level.
        exclude: Materials to leave as they are.
        erase_stencil: Colours, as #RRGGBB, of lettering to remove before projecting.
        facing: From 0.6 to 1: how squarely a surface must face the camera to take the picture.
    """
    try:
        run = assets.project_photo(
            RunStore(ctx.deps.data_dir),
            active_project(ctx),
            asset_id,
            version,
            azimuth,
            elevation,
            exclude,
            erase_stencil,
            facing,
        )
    except (ValueError, PipelineError) as exc:
        raise refused(exc) from None
    audit_call(ctx, "studio.asset.run", asset_id)
    summary = {"run_id": run["id"], "warnings": run["warnings"]}
    return [summary, *(picture(p) for p in run["images"])]
