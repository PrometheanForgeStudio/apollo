"""What the assistant, and agents over MCP, can do with the studio.

Tools that only read are also offered over MCP, so Claude Code, omp and other agents see the
library, plans and runs. Tools that change something ask an admin in the chat first.
"""

import re
from pathlib import Path
from typing import Any

from pydantic_ai import BinaryContent, ModelRetry, RunContext, Tool
from sqlmodel import Session

from prometheus import audit
from prometheus.studio import assets
from prometheus.studio.env import pipeline_settings
from prometheus.studio.pipeline import PipelineError, run_json
from prometheus.studio.projects import ProjectStore
from prometheus.studio.runs import RunStore, tail
from prometheus.tooling import ToolContext


def _project(ctx: RunContext[ToolContext]):
    return ProjectStore(ctx.deps.data_dir).active()


def _record(ctx: RunContext[ToolContext], action: str, target: str) -> None:
    with Session(ctx.deps.engine) as db:
        audit.record(db, ctx.deps.username, f"{action}.assistant", target)


def studio_project(ctx: RunContext[ToolContext]) -> dict:
    """The project opened last: its folder, asset library and source-assets folder."""
    p = _project(ctx)
    return {
        "name": p.name,
        "title": p.title,
        "folder": str(p.folder) if p.folder else None,
        "repo_root": str(p.repo_root) if p.repo_root else None,
        "library": str(p.library),
        "source_assets": str(p.source_assets),
    }


def list_assets(ctx: RunContext[ToolContext]) -> dict:
    """Every asset in the library with its latest version, level and licence."""
    return assets.list_assets(_project(ctx))


def show_asset(ctx: RunContext[ToolContext], asset_id: str, version: str | None = None) -> dict:
    """One asset, or one version's manifest (stages, approvals, artifacts, validation, licence).
    A run stops at each approval, so look at `approvals`: `change` runs a script, `validate`
    accepts its result, and both are the person's.

    Args:
        asset_id: From list_assets.
        version: Like v0001. Leave out for the asset's overview.
    """
    try:
        out = _without_scripts(assets.show(_project(ctx), asset_id, version))
        if version is None and out.get("latest"):
            # The overview alone would not say what the newest version waits for.
            latest = assets.show(_project(ctx), asset_id, out["latest"])
            out["latest_status"] = latest.get("status")
            out["latest_approvals"] = latest.get("approvals")
        return out
    except (ValueError, PipelineError) as exc:
        raise _refused(exc) from None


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


def read_script_log(ctx: RunContext[ToolContext], asset_id: str, version: str) -> str:
    """What a version's Blender script printed, or why it failed. Empty until a person has
    approved it and it has run.

    Args:
        asset_id: From list_assets.
        version: Like v0001.
    """
    try:
        record = assets.show(_project(ctx), asset_id, version)
    except (ValueError, PipelineError) as exc:
        raise _refused(exc) from None
    log = record.get("stages", {}).get("change", {}).get("log")
    path = assets.version_file(_project(ctx), asset_id, version, log) if log else None
    return tail(path, 12_000) if path else "The script has not run."


def list_pipelines(ctx: RunContext[ToolContext]) -> list:
    """Every asset pipeline and the parameters it takes."""
    return run_json(_project(ctx), "pipeline", "list")


def plan_pipeline(ctx: RunContext[ToolContext], pipeline: str, params: dict[str, Any]) -> dict:
    """Which provider would do each stage and whether this machine can run it. Runs nothing.

    Args:
        pipeline: From list_pipelines.
        params: Parameter values by name.
    """
    return assets.plan(_project(ctx), pipeline, params)


def list_providers(ctx: RunContext[ToolContext]) -> list:
    """The tools and models Apollo can use, whether they run here, and their licences."""
    providers = run_json(_project(ctx), "provider", "list")["providers"]
    keys = ("id", "name", "assessment", "licences", "remote")
    return [{k: p[k] for k in keys} for p in providers]


def list_runs(ctx: RunContext[ToolContext], limit: int = 20) -> list:
    """The newest pipeline runs and their status.

    Args:
        limit: How many, at most 100.
    """
    keys = ("id", "title", "status", "created_at", "ended_at", "exit_code")
    runs = RunStore(ctx.deps.data_dir).all()[: max(1, min(limit, 100))]
    # A change's title would carry its whole script.
    return [
        {k: r[k] for k in keys} | {"title": r["title"].split("--param=")[0][:200]} for r in runs
    ]


def read_run_log(ctx: RunContext[ToolContext], run_id: str) -> str:
    """The end of one run's log.

    Args:
        run_id: From list_runs.
    """
    return tail(RunStore(ctx.deps.data_dir).log_path(run_id), 12_000)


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
    record = assets.create(_project(ctx), name, category, engine, brief)
    _record(ctx, "studio.asset.create", record["id"])
    return record


def run_pipeline(
    ctx: RunContext[ToolContext], asset_id: str, pipeline: str, params: dict[str, Any]
) -> dict:
    """Run a pipeline as a new version of an asset. Heavy work queues. Never uses remote services.

    Args:
        asset_id: From list_assets or create_asset.
        pipeline: From list_pipelines.
        params: Parameter values by name.
    """
    runs = RunStore(ctx.deps.data_dir)
    run = assets.start_run(runs, _project(ctx), asset_id, pipeline, params)
    _record(ctx, "studio.asset.run", asset_id)
    return {"run_id": run["id"], "status": run["status"]}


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
    out = run_json(_project(ctx), "asset", "publish", *args)
    _record(ctx, "studio.asset.publish", asset_id)
    return out


def list_notes(ctx: RunContext[ToolContext], asset_id: str) -> list:
    """The change requests a person pinned on an asset. `state` is open, waiting (a change is
    queued or waits for approval), changed (made, not yet accepted), done or declined.
    `last_error` says why the newest try failed: correct the script and call change_model again.
    `point_blender` is the pinned spot in Blender's axes (z up), in metres.

    Args:
        asset_id: From list_assets.
    """
    return assets.notes(_project(ctx), asset_id)


PROPOSES = {"proposes": True}
"""Only queues work, or writes inside the library, so agents over MCP may have it too."""
SKILL = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")


def _refused(exc: Exception) -> ModelRetry:
    return ModelRetry(str(exc))  # said to the model, so that it can correct itself


def _skills() -> Path:
    return pipeline_settings().pipeline_dir / "skills"


def list_skills(ctx: RunContext[ToolContext]) -> list:
    """How to work in Apollo: read the skill that fits before creating, changing, reviewing or
    finishing an asset. Each lists its reference files.
    """
    out = []
    for skill in sorted(_skills().glob("*/SKILL.md")):
        front = skill.read_text("utf-8").split("---")[1]
        about = re.search(r"^description:\s*(.+)$", front, re.M)
        files = sorted(p.relative_to(skill.parent).as_posix() for p in skill.parent.rglob("*.md"))
        out.append(
            {
                "name": skill.parent.name,
                "description": about.group(1) if about else "",
                "files": files,
            }
        )
    return out


def read_skill(ctx: RunContext[ToolContext], name: str, path: str = "SKILL.md") -> str:
    """One skill, or one of its reference files.

    Args:
        name: From list_skills.
        path: From that skill's files.
    """
    root = (_skills() / name).resolve()
    target = (root / path).resolve()
    if not SKILL.fullmatch(name) or not target.is_relative_to(root) or not target.is_file():
        raise ModelRetry("No such skill file; see list_skills")
    return target.read_text("utf-8")


def _picture(path: Path | str) -> BinaryContent:
    path = Path(path)
    kind = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
    return BinaryContent(path.read_bytes(), media_type=kind.get(path.suffix, "image/png"))


def view_model(ctx: RunContext[ToolContext], asset_id: str, version: str) -> list:
    """See a version: front, side, back, three-quarter and close-up views, once in its materials
    and once in plain clay for judging the shape. Each picture reads: top row front,
    three-quarter left, three-quarter right; bottom row right side, back left, close-up of the
    top. The underside is in none of them. If you cannot see images, say that you have not
    looked, and ask the person to.

    Args:
        asset_id: From list_assets.
        version: Like v0001.
    """
    try:
        out = assets.check_version(_project(ctx), asset_id, version, "views")
    except (ValueError, PipelineError) as exc:
        raise _refused(exc) from None
    return [f"{asset_id} {version}", *(_picture(p) for p in out["images"])]


def view_reference(ctx: RunContext[ToolContext], asset_id: str) -> list:
    """The picture the asset should look like, if the person gave one.

    Args:
        asset_id: From list_assets.
    """
    path = assets.reference(_project(ctx), asset_id)
    return [_picture(path)] if path else ["This asset has no reference picture."]


def view_note(ctx: RunContext[ToolContext], asset_id: str, note_id: str) -> list:
    """What the person was looking at when they wrote a note.

    Args:
        asset_id: From list_assets.
        note_id: From list_notes.
    """
    path = assets.note_shot(_project(ctx), asset_id, note_id)
    return [_picture(path)] if path else ["That note has no screenshot."]


def check_model(
    ctx: RunContext[ToolContext], asset_id: str, version: str, kind: str, process: str = "fdm"
) -> dict:
    """Measure a version. Changes nothing.

    Args:
        asset_id: From list_assets.
        version: Like v0001.
        kind: uv, print, or fidelity (against the reference picture).
        process: For print: fdm or resin.
    """
    try:
        return assets.check_version(_project(ctx), asset_id, version, kind, process)
    except (ValueError, PipelineError) as exc:
        raise _refused(exc) from None


def list_project_models(ctx: RunContext[ToolContext]) -> list:
    """Model files (.glb) already in the project folder that could become assets."""
    return assets.project_models(_project(ctx))


def search_polyhaven(ctx: RunContext[ToolContext], query: str, type: str = "textures") -> list:
    """Free CC0 scans on polyhaven.com. Pass a result's id as `textures` to create_model or
    change_model, as "id:1k".

    Args:
        query: Words, like "rusty metal".
        type: textures, models or hdris.
    """
    args = ["polyhaven", "search", f"--type={assets.check(assets.PIPELINE, type, 'type')}"]
    try:
        return run_json(_project(ctx), *args, f"--query={query[:100]}")["results"]
    except PipelineError as exc:
        raise _refused(exc) from None


def search_market(ctx: RunContext[ToolContext], query: str, source: str = "sketchfab") -> list:
    """Downloadable models on sketchfab.com or poly.pizza, with author and declared licence.
    Poly Pizza needs the person's key, set on the Models & tools page.

    Args:
        query: Words, like "wooden barrel".
        source: sketchfab or polypizza.
    """
    try:
        return assets.search_market(ctx.deps.data_dir, _project(ctx), source, query)
    except (ValueError, PipelineError) as exc:
        raise _refused(exc) from None


def get_market_model(
    ctx: RunContext[ToolContext], source: str, model_id: str, name: str, category: str = "prop"
) -> dict:
    """Ask to bring a marketplace model in as a new asset. A person sees its author, licence and
    size on the asset's page and approves the download: you cannot approve it. Tell them the
    licence; do not pick a non-commercial model for a commercial game without saying so.

    Args:
        source: sketchfab or polypizza.
        model_id: A result's id from search_market.
        name: The new asset's name.
        category: The asset's category.
    """
    try:
        out = assets.from_market(
            RunStore(ctx.deps.data_dir), _project(ctx), source, model_id, name, category
        )
    except (ValueError, PipelineError) as exc:
        raise _refused(exc) from None
    _record(ctx, "studio.asset.create", out["asset_id"])
    return out | {"next": "A person approves the download on the asset's page."}


def reply_to_note(ctx: RunContext[ToolContext], asset_id: str, note_id: str, text: str) -> dict:
    """Answer on a note's thread, for example with a question or what was changed.

    Args:
        asset_id: From list_assets.
        note_id: From list_notes.
        text: The reply.
    """
    note = assets.reply_note(_project(ctx), asset_id, note_id, text, "assistant")
    _record(ctx, "studio.note.reply", asset_id)
    return note


def add_note(ctx: RunContext[ToolContext], asset_id: str, version: str, text: str) -> dict:
    """Write down something wrong with a version, for example what a review found.

    Args:
        asset_id: From list_assets.
        version: Like v0001.
        text: What is wrong.
    """
    note = assets.add_note(_project(ctx), asset_id, version, text, None, "assistant")
    _record(ctx, "studio.note.add", asset_id)
    return note


def _queued(run: dict) -> dict:
    return {
        "run_id": run["id"],
        "next": "A person approves the script on the asset's page. The run shows completed when "
        "it stops there. Watch show_asset's approvals; after `change`, the person also accepts "
        "`validate`. You can view_model and read_script_log as soon as the script has run.",
    }


def create_model(
    ctx: RunContext[ToolContext], asset_id: str, script: str, textures: list[str] | None = None
) -> dict:
    """Build a new model with a Blender Python script, as a new version of an asset. A person
    reads and approves the script before it runs: you cannot approve it. Before writing the
    script, call read_skill("create-asset").

    The script runs in headless Blender in an empty scene, with `bpy`, `bmesh`, `mathutils`,
    `TEXTURES` and Apollo's `common` helpers (mesh_objects, join, bounds, select_only,
    apply_transforms, ensure_uvs, origin_to_base, material(name, rgb, roughness, metallic))
    already imported. Metres, z up, origin at the
    base. The model is exported for you. Do not read or write other files or use the network.
    In a long script call common.live() after each big step: the asset's page then shows the model.

    Args:
        asset_id: From create_asset or list_assets.
        script: The Python to run, at most 20000 characters.
        textures: Poly Haven textures to download for it, as "id:1k". TEXTURES[id] has their paths.
    """
    runs = RunStore(ctx.deps.data_dir)
    try:
        run = assets.create_model(runs, _project(ctx), asset_id, script, textures)
    except (ValueError, PipelineError) as exc:
        raise _refused(exc) from None
    _record(ctx, "studio.asset.create_model", asset_id)
    return _queued(run)


def change_model(
    ctx: RunContext[ToolContext],
    asset_id: str,
    version: str,
    script: str,
    note_ids: list[str] | None = None,
    textures: list[str] | None = None,
) -> dict:
    """Change a model with a Blender Python script, as a new version. A person reads and approves
    the script before it runs: you cannot approve it. Before writing the script, call
    read_skill("change-asset").

    The script runs in headless Blender with the version's model loaded in an empty scene. `bpy`,
    `bmesh`, `mathutils`, `TEXTURES` and Apollo's `common` helpers (mesh_objects, join, bounds,
    select_only, apply_transforms, ensure_uvs, origin_to_base, material) are already imported.
    You do not know the objects' names: take them from common.mesh_objects(), never by name.
    Only change the
    scene: the model is exported for you. The model's origin is at its base and z is up, in metres:
    keep it so. Do not read or write other files or use the network. A rigged model must keep its
    bones and animations. In a long script, common.live() after a step shows it on the page.

    Args:
        asset_id: From list_assets.
        version: The version to change, like v0001.
        script: The Python to run, at most 20000 characters.
        note_ids: The notes this answers, from list_notes.
        textures: Poly Haven textures to download for it, as "id:1k". TEXTURES[id] has their paths.
    """
    runs = RunStore(ctx.deps.data_dir)
    project = _project(ctx)
    try:
        versions = assets.show(project, asset_id)["versions"]
        if version not in versions:
            raise ValueError(f"No version {version}. {asset_id} has {', '.join(versions)}")
        run = assets.change(runs, project, asset_id, version, script, note_ids or [], textures)
    except (ValueError, PipelineError) as exc:
        raise _refused(exc) from None
    _record(ctx, "studio.asset.change", asset_id)
    return _queued(run)


def add_finishes(
    ctx: RunContext[ToolContext], asset_id: str, version: str, finishes: list[dict[str, Any]]
) -> dict:
    """Colour variants inside one model file, as a new version. No script runs.

    Args:
        asset_id: From list_assets.
        version: The version to start from.
        finishes: [{"name": "Red", "materials": {"Paint": [0.8, 0.1, 0.1]}}], colours 0 to 1.
    """
    try:
        run = assets.finishes(
            RunStore(ctx.deps.data_dir), _project(ctx), asset_id, version, finishes
        )
    except (ValueError, PipelineError) as exc:
        raise _refused(exc) from None
    _record(ctx, "studio.asset.finishes", asset_id)
    return {"run_id": run["id"], "status": run["status"]}


def duplicate_model(ctx: RunContext[ToolContext], asset_id: str, version: str, name: str) -> dict:
    """A new asset starting as a copy of a version, to make a variation without touching the
    original.

    Args:
        asset_id: From list_assets.
        version: The version to copy.
        name: The new asset's name.
    """
    try:
        out = assets.duplicate(RunStore(ctx.deps.data_dir), _project(ctx), asset_id, version, name)
    except (ValueError, PipelineError) as exc:
        raise _refused(exc) from None
    _record(ctx, "studio.asset.duplicate", out["asset_id"])
    return out


def import_project_model(
    ctx: RunContext[ToolContext], path: str, name: str, category: str = "prop"
) -> dict:
    """Make an asset from a model file in the project folder. The file is copied.

    Args:
        path: From list_project_models.
        name: The new asset's name.
        category: prop, environment or character.
    """
    try:
        out = assets.import_model(RunStore(ctx.deps.data_dir), _project(ctx), path, name, category)
    except (ValueError, PipelineError) as exc:
        raise _refused(exc) from None
    _record(ctx, "studio.asset.import", out["asset_id"])
    return out


def export_model(ctx: RunContext[ToolContext], asset_id: str, version: str, format: str) -> dict:
    """Write a version as a file to take elsewhere, kept with the asset. Publishing into the
    game is publish_asset.

    Args:
        asset_id: From list_assets.
        version: Like v0001.
        format: glb, fbx (Unity, Unreal), usdz (Apple AR), stl or 3mf (3D printing), stl-flat
            (nearly flat faces made exactly flat, for printing), coupon (a test print that
            measures the printer's clearance for joints), lods (the model with half and quarter
            triangle copies, zipped, for distance) or web (a smaller GLB with WebP textures and
            Draco meshes, for loaders that read them).
    """
    try:
        out = assets.convert(_project(ctx), asset_id, version, format)
    except (ValueError, PipelineError) as exc:
        raise _refused(exc) from None
    _record(ctx, "studio.asset.convert", asset_id)
    return out


def project_photo(
    ctx: RunContext[ToolContext],
    asset_id: str,
    version: str,
    azimuth: float = 0,
    elevation: float = 0,
) -> dict:
    """Put the reference picture's own detail (lettering, a logo, wear) onto the model, as a new
    version. Only works when the model already matches the picture's outline closely; run the
    fidelity check first.

    Args:
        asset_id: From list_assets.
        version: Like v0001.
        azimuth: Degrees round the model the picture was taken from; 0 is the front.
        elevation: Degrees above level.
    """
    try:
        run = assets.project_photo(
            RunStore(ctx.deps.data_dir), _project(ctx), asset_id, version, azimuth, elevation
        )
    except (ValueError, PipelineError) as exc:
        raise _refused(exc) from None
    _record(ctx, "studio.asset.run", asset_id)
    return {"run_id": run["id"], "warnings": run["warnings"]}


TOOLS = (
    Tool(studio_project),
    Tool(list_skills),
    Tool(read_skill),
    Tool(list_assets),
    Tool(show_asset),
    Tool(list_pipelines),
    Tool(plan_pipeline),
    Tool(list_providers),
    Tool(list_runs),
    Tool(read_run_log),
    Tool(read_script_log),
    Tool(list_notes),
    Tool(view_model),
    Tool(view_reference),
    Tool(view_note),
    Tool(check_model),
    Tool(list_project_models),
    Tool(search_polyhaven),
    Tool(search_market),
    *(
        Tool(f, requires_approval=True, metadata=PROPOSES)
        for f in (
            create_asset,
            create_model,
            get_market_model,
            change_model,
            add_note,
            reply_to_note,
            add_finishes,
            duplicate_model,
            import_project_model,
            export_model,
            project_photo,
        )
    ),
    Tool(run_pipeline, requires_approval=True),
    Tool(publish_asset, requires_approval=True),
)
