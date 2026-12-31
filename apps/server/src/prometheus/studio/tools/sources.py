"""Where free and marketplace material comes from."""

from pydantic_ai import RunContext

from hephaestus_server.process import PipelineError, run_json
from hephaestus_server.runs import RunStore
from muse_studio import assets
from muse_studio.agent_context import active_project, audit_call
from prometheus.studio import market
from prometheus.studio.tools.common import refused
from prometheus.tooling import ToolContext


def search_polyhaven(ctx: RunContext[ToolContext], query: str, type: str = "textures") -> list:
    """Free CC0 scans on polyhaven.com. Download one with get_polyhaven, by its id.

    Args:
        query: Words, like "rusty metal".
        type: textures, models or hdris.
    """
    args = ["polyhaven", "search", f"--type={assets.check(assets.PIPELINE, type, 'type')}"]
    try:
        return run_json(active_project(ctx), *args, f"--query={query[:100]}")["results"]
    except PipelineError as exc:
        raise refused(exc) from None


def get_polyhaven(
    ctx: RunContext[ToolContext], asset_id: str, polyhaven_id: str, resolution: str = "1k"
) -> dict:
    """Download a CC0 texture, model or HDRI from polyhaven.com for a model's build scripts, which
    have no network of their own. A person approves each download. Returns the files' paths,
    to use in run_build_script. Then record it with log_asset in a script.

    Args:
        asset_id: The asset you are building, from list_assets or create_asset.
        polyhaven_id: From search_polyhaven.
        resolution: 1k, 2k or 4k.
    """
    args = [
        assets.check(assets.PIPELINE, polyhaven_id, "Poly Haven id"),
        f"--asset={assets.check(assets.ASSET_ID, asset_id, 'asset id')}",
        f"--resolution={assets.check(assets.PIPELINE, resolution, 'resolution')}",
    ]
    try:
        out = run_json(active_project(ctx), "polyhaven", "fetch", *args, timeout=assets.BUILD)
    except PipelineError as exc:
        raise refused(exc) from None
    audit_call(ctx, "studio.asset.download", asset_id)
    return out


def search_market(ctx: RunContext[ToolContext], query: str, source: str = "sketchfab") -> list:
    """Downloadable models on sketchfab.com, poly.pizza or fab.com (free glTF listings), with author
    and declared licence. Poly Pizza needs the person's key, set on the Models & tools page. A
    person accepts each Fab listing's licence when they approve its download.

    Args:
        query: Words, like "wooden barrel".
        source: sketchfab, polypizza or fab.
    """
    try:
        return market.search_market(ctx.deps.data_dir, active_project(ctx), source, query)
    except (ValueError, PipelineError) as exc:
        raise refused(exc) from None


def get_market_model(
    ctx: RunContext[ToolContext], source: str, model_id: str, name: str, category: str = "prop"
) -> dict:
    """Ask to bring a marketplace model in as a new asset. A person sees its author, licence and
    size on the asset's page and approves the download: you cannot approve it. Tell them the
    licence; do not pick a non-commercial model for a commercial game without saying so.

    Args:
        source: sketchfab, polypizza or fab.
        model_id: A result's id from search_market.
        name: The new asset's name.
        category: The asset's category.
    """
    try:
        out = market.from_market(
            RunStore(ctx.deps.data_dir), active_project(ctx), source, model_id, name, category
        )
    except (ValueError, PipelineError) as exc:
        raise refused(exc) from None
    audit_call(ctx, "studio.asset.create", out["asset_id"])
    return out | {"next": "A person approves the download on the asset's page."}
