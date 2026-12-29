"""The asset library: its assets, their logs, and what goes in and out of it."""

from typing import Any

from pydantic_ai import RunContext

from prometheus.studio import assets
from prometheus.studio.agent_context import active_project, audit_call
from prometheus.studio.pipeline import PipelineError, run_json
from prometheus.studio.runs import RunStore
from prometheus.studio.tools.common import refused
from prometheus.tooling import ToolContext


def list_assets(ctx: RunContext[ToolContext]) -> dict:
    """Every asset in the library with its latest version, level and licence."""
    return assets.list_assets(active_project(ctx))


def show_asset(ctx: RunContext[ToolContext], asset_id: str, version: str | None = None) -> dict:
    """One asset, or one version's manifest (stages, approvals, artifacts, validation, licence).
    A run stops at each approval, so look at `approvals`: `change` runs a script, `validate`
    accepts its result, and both are the person's.

    Args:
        asset_id: From list_assets.
        version: Like v0001. Leave out for the asset's overview.
    """
    try:
        out = _without_scripts(assets.show(active_project(ctx), asset_id, version))
        if version is None and out.get("latest"):
            # The overview alone would not say what the newest version waits for.
            latest = assets.show(active_project(ctx), asset_id, out["latest"])
            out["latest_status"] = latest.get("status")
            out["latest_approvals"] = latest.get("approvals")
        return out
    except (ValueError, PipelineError) as exc:
        raise refused(exc) from None


def _without_scripts(value: Any) -> Any:
    """The manifest keeps each script several times over; its file is enough."""
    if isinstance(value, dict):
        long = "(left out: the script is in the version's files)"
        return {
            k: long
            if k == "script" and isinstance(v, str) and len(v) > 200
            else _without_scripts(v)
            for k, v in value.items()
        }
    return [_without_scripts(v) for v in value] if isinstance(value, list) else value


def create_asset(
    ctx: RunContext[ToolContext],
    name: str,
    category: str = "prop",
    engine: str = "godot",
    brief: str = "",
) -> dict:
    """Create an empty asset in the library.

    Args:
        name: Shown to people.
        category: prop, environment, character, sprite, texture, ui, audio, music, vfx or other.
        engine: godot, unreal, unity or generic.
        brief: What it is and where it is used.
    """
    record = assets.create(active_project(ctx), name, category, engine, brief)
    audit_call(ctx, "studio.asset.create", record["id"])
    return record


def update_asset(ctx: RunContext[ToolContext], asset_id: str, changes: dict[str, Any]) -> dict:
    """Change an asset's details: name, category, tags, brief, kind (hero, prop, background),
    target (web, mobile, desktop, print), tier (lightweight, balanced, detailed) or style.
    The target and tier decide what validation warns about.

    Args:
        asset_id: From list_assets.
        changes: Only what changes, like {"target": "web", "tags": ["tavern"]}.
    """
    try:
        out = assets.set_details(active_project(ctx), asset_id, changes)
    except (ValueError, PipelineError) as exc:
        raise refused(exc) from None
    audit_call(ctx, "studio.asset.update", asset_id)
    return out


def duplicate_model(ctx: RunContext[ToolContext], asset_id: str, version: str, name: str) -> dict:
    """A new asset starting as a copy of a version, to make a variation without touching the
    original.

    Args:
        asset_id: From list_assets.
        version: The version to copy.
        name: The new asset's name.
    """
    try:
        out = assets.duplicate(
            RunStore(ctx.deps.data_dir), active_project(ctx), asset_id, version, name
        )
    except (ValueError, PipelineError) as exc:
        raise refused(exc) from None
    audit_call(ctx, "studio.asset.duplicate", out["asset_id"])
    return out


def make_variations(
    ctx: RunContext[ToolContext],
    asset_id: str,
    version: str,
    variations: list[dict[str, str]],
    copy_notes: bool = True,
) -> list:
    """Variations of a version, each a new asset copied from it, with what should be different
    pinned as its first note. Then work through each one's notes with run_build_script
    and import each result. The original is
    not touched.

    Args:
        asset_id: From list_assets.
        version: The version to start from.
        variations: [{"name": "Oak barrel, iron bands", "change": "Add two iron bands"}].
        copy_notes: Carry the original's open notes over too.
    """
    try:
        out = assets.make_variations(
            RunStore(ctx.deps.data_dir),
            active_project(ctx),
            asset_id,
            version,
            variations,
            copy_notes,
        )
    except (ValueError, PipelineError) as exc:
        raise refused(exc) from None
    audit_call(ctx, "studio.asset.variations", asset_id)
    return out


def create_batch(
    ctx: RunContext[ToolContext],
    title: str,
    items: list[dict[str, str]],
    target: str | None = None,
    tier: str | None = None,
    style: str | None = None,
    palette: str | None = None,
) -> dict:
    """Several assets with one look: creates an asset for each item and keeps the list, so that the
    work can be followed and resumed. Nothing is built. Then make each in the open Blender
    (Blender MCP) and import it with its asset_id, one after another.

    Args:
        title: Names the batch.
        items: Each {"name", "brief", "category", "method"}; method is scripted (default),
            marketplace, ai or geometry-nodes.
        target: web, mobile, desktop or print, for all of them.
        tier: lightweight, balanced or detailed.
        style: The shared style, in words.
        palette: The shared colours and materials, in words or as texture ids.
    """
    spec = {"title": title, "items": items, "target": target, "tier": tier, "style": style}
    spec["palette"] = palette
    try:
        out = assets.new_batch(active_project(ctx), {k: v for k, v in spec.items() if v})
    except (ValueError, PipelineError) as exc:
        raise refused(exc) from None
    audit_call(ctx, "studio.batch.create", out["id"])
    return out


def get_batch(ctx: RunContext[ToolContext], batch_id: str | None = None) -> Any:
    """A batch and where each of its assets stands (to do, queued, waiting for you, done, failed),
    or every batch when no id is given. Read it to go on where a batch stopped.

    Args:
        batch_id: From create_batch.
    """
    try:
        if batch_id:
            return assets.batch(active_project(ctx), batch_id)
        return assets.batches(active_project(ctx))
    except (ValueError, PipelineError) as exc:
        raise refused(exc) from None


def list_project_models(ctx: RunContext[ToolContext]) -> list:
    """GLB, glTF, FBX, OBJ, STL and blend files in the project folder that could become assets."""
    return assets.project_models(active_project(ctx))


def import_project_model(
    ctx: RunContext[ToolContext],
    path: str,
    name: str,
    category: str = "prop",
    asset_id: str = "",
    version: str = "",
    note_ids: list[str] | None = None,
    max_triangles: int | None = None,
) -> dict:
    """Make an asset from a model file in the project folder, or a new version of an asset you
    name. This is how models you make or change with run_build_script come back:
    export a GLB to apollo/incoming/ in the project folder and import it. The file is copied.

    Args:
        path: From list_project_models.
        name: The new asset's name.
        category: prop, environment or character.
        asset_id: Add the file to this asset as its next version; name and category are kept.
        version: The version you started from, when you changed one: its licences and finishes are
            kept, and the import stops if bones or motions were lost.
        note_ids: The notes this change answers, from list_notes.
        max_triangles: The triangle budget to report against.
    """
    try:
        runs = RunStore(ctx.deps.data_dir)
        out = assets.import_model(
            runs,
            active_project(ctx),
            path,
            name,
            category,
            asset_id,
            version,
            note_ids,
            max_triangles,
        )
    except (ValueError, PipelineError) as exc:
        raise refused(exc) from None
    audit_call(ctx, "studio.asset.import", out["asset_id"])
    return out


def export_model(
    ctx: RunContext[ToolContext],
    asset_id: str,
    version: str,
    format: str,
    formats: list[str] | None = None,
    coupon_shape: str | None = None,
    coupon_peg_mm: float | None = None,
    coupon_clear_mm: list[float] | None = None,
    max_texture: int | None = None,
) -> dict:
    """Write a version as a file to take elsewhere, kept with the asset. Publishing into the
    game is publish_asset.

    Args:
        asset_id: From list_assets.
        version: Like v0001.
        format: glb, fbx (Unity, Unreal), usdz (Apple AR), stl or 3mf (3D printing), stl-flat
            (nearly flat faces made exactly flat, for printing), coupon (a test print that
            measures the printer's clearance for joints), stl-parts (a zip with one STL for each
            part), lods (the model with half and quarter triangle copies, zipped, for distance),
            web (a smaller GLB with WebP textures and Draco meshes, for loaders that read them),
            meshopt (geometry compressed with EXT_meshopt_compression), ktx2 (meshopt plus KTX2
            textures, for loaders with a KTX2 transcoder),
            blend (to go on in Blender) or bundle (several of these in one zip with a sheet that
            says what each is for and the licences).
        formats: With bundle: the formats to put in it.
        coupon_shape: With coupon: diamond (a peg lying on its side, the default) or round (a peg
            standing up).
        coupon_peg_mm: With coupon: the peg's side or diameter.
        coupon_clear_mm: With coupon: the clearances per face to try, like [0.1, 0.2, 0.3].
        max_texture: With web: no texture wider or taller than this many pixels, like 1024.
    """
    try:
        coupon = {"shape": coupon_shape, "peg_mm": coupon_peg_mm, "clear_mm": coupon_clear_mm}
        out = assets.convert(
            active_project(ctx),
            asset_id,
            version,
            format,
            formats,
            coupon=coupon,
            max_texture=max_texture,
        )
    except (ValueError, PipelineError) as exc:
        raise refused(exc) from None
    audit_call(ctx, "studio.asset.convert", asset_id)
    return out


def publish_asset(ctx: RunContext[ToolContext], asset_id: str, version: str) -> dict:
    """Put a packaged version into the game folder, replacing what was published before.

    Args:
        asset_id: From list_assets.
        version: A version show_asset says is exported.
    """
    args = [
        assets.check(assets.ASSET_ID, asset_id, "asset id"),
        f"--version={assets.check(assets.VERSION, version, 'version')}",
    ]
    out = run_json(active_project(ctx), "asset", "publish", *args)
    audit_call(ctx, "studio.asset.publish", asset_id)
    return out


def read_asset_log(ctx: RunContext[ToolContext], asset_id: str) -> str:
    """The asset's production log. Read it before going on with work on an asset.

    Args:
        asset_id: From list_assets.
    """
    try:
        return assets.read_log(active_project(ctx), asset_id) or "Nothing has been logged yet."
    except (ValueError, PipelineError) as exc:
        raise refused(exc) from None


def log_asset(ctx: RunContext[ToolContext], asset_id: str, text: str) -> str:
    """Add to the asset's production log: what was asked, what you assumed, each review round's
    findings, licences, and where the work stands. Entries are only ever added.

    Args:
        asset_id: From list_assets.
        text: Markdown.
    """
    try:
        assets.add_to_log(active_project(ctx), asset_id, text)
    except (ValueError, PipelineError) as exc:
        raise refused(exc) from None
    audit_call(ctx, "studio.asset.log", asset_id)
    return "Added."
