"""What the assistant, and agents over MCP, can do with the studio.

Tools that only read are also offered over MCP, so Claude Code, omp and other agents see the
library, plans and runs. Tools that change something ask an admin in the chat first.
"""

from pathlib import Path
from typing import Any

from pydantic_ai import BinaryContent, ModelRetry, RunContext, Tool
from sqlmodel import Session

from prometheus import audit
from prometheus.api.settings import load_ai_settings
from prometheus.assistant import knowledge
from prometheus.studio import assets, commands, team
from prometheus.studio.agent_ui import UI_TOOLS
from prometheus.studio.env import pipeline_settings
from prometheus.studio.game_tools import GAME_TOOLS
from prometheus.studio.page_tools import PAGE_TOOLS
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
    `past_minutes` is how long it took here before, once it has finished three times.

    Args:
        pipeline: From list_pipelines.
        params: Parameter values by name.
    """
    project = _project(ctx)
    past = assets.past_minutes(project, pipeline)
    return assets.plan(project, pipeline, params) | {"past_minutes": past}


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


def _no_scripts(pipeline: str) -> None:
    if pipeline in ("change-3d", "create-3d"):
        raise ModelRetry(
            "Agents make and change models with run_build_script, then import the result with "
            "import_project_model (see read_skill change-asset)."
        )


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
    _no_scripts(pipeline)
    runs = RunStore(ctx.deps.data_dir)
    run = assets.start_run(runs, _project(ctx), asset_id, pipeline, params)
    _record(ctx, "studio.asset.run", asset_id)
    return {"run_id": run["id"], "status": run["status"]}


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
    apollo/incoming/. Read the change-asset skill's references/blender.md first. This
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
        out = assets.build(_project(ctx), asset_id, name, code, start, look)
    except (ValueError, PipelineError) as exc:
        raise _refused(exc) from None
    _record(ctx, "studio.asset.script", asset_id)
    pictures = out.pop("images")
    return [out, *(_picture(p) for p in pictures)]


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
    `last_error` says why the newest try failed: fix it with run_build_script and import it again.
    `point_blender` is the pinned spot in Blender's axes (z up), in metres.

    Args:
        asset_id: From list_assets.
    """
    return assets.notes(_project(ctx), asset_id)


def list_commands(ctx: RunContext[ToolContext], name: str = "") -> Any:
    """The pipeline commands run_command can run. Without a name, every command and what it
    does; with one, the values it takes.

    Args:
        name: A command from this list, like "polyhaven search".
    """
    found = commands.for_agents(commands.tree(_project(ctx)))
    if not name:
        return [{"name": n, "help": c.get("help") or ""} for n, c in found.items()]
    command = _command(found, name)
    keys = ("dest", "help", "kind", "required", "default", "choices")
    return {
        "name": name,
        "help": command.get("help") or "",
        "values": [{k: o.get(k) for k in keys} for o in command["options"]],
    }


def _command(found: dict[str, dict], name: str) -> dict:
    if name in commands.NOT_FOR_AGENTS:
        raise ModelRetry(commands.NOT_FOR_AGENTS[name])
    if name not in found:
        raise ModelRetry("No such command. See list_commands.")
    return found[name]


def run_command(
    ctx: RunContext[ToolContext], command: str, values: dict[str, str | bool] | None = None
) -> dict:
    """Run a pipeline command from list_commands. It shows under Runs: check its status with
    list_runs and read what it printed with read_run_log. Never uses remote services.

    Args:
        command: Its name, like "polyhaven search".
        values: Values by `dest`, from list_commands with this command's name.
    """
    project = _project(ctx)
    found = _command(commands.for_agents(commands.tree(project)), command)
    values = values or {}
    unknown = set(values) - {o["dest"] for o in found["options"]}
    if unknown:
        raise ModelRetry(f"{command} takes no {', '.join(sorted(unknown))}")
    try:
        runs = RunStore(ctx.deps.data_dir)
        run = assets.start_command(runs, project, found["path"], values)
    except (ValueError, PipelineError) as exc:
        raise _refused(exc) from None
    _record(ctx, "studio.command.run", run["title"][:200])
    return {"run_id": run["id"], "status": run["status"]}


PROPOSES = {"proposes": True}
"""Only queues work, or writes inside the library, so agents over MCP may have it too."""


def _refused(exc: Exception) -> ModelRetry:
    return ModelRetry(str(exc))  # said to the model, so that it can correct itself


def skills_root() -> Path:
    return pipeline_settings().pipeline_dir / "skills"


def _skill_folders(ctx: RunContext[ToolContext]) -> dict[str, Path]:
    """The skills the agent may see: the app's and the admin's own, minus the switched off."""
    with Session(ctx.deps.engine) as db:
        off = load_ai_settings(db).disabled_skills
    found = knowledge.skill_folders(ctx.deps.data_dir, [skills_root()])
    return {name: folder for name, (folder, _) in found.items() if name not in off}


def list_skills(ctx: RunContext[ToolContext]) -> list:
    """How to work in Apollo: read the skill that fits before creating, changing, reviewing or
    finishing an asset, or a task one of the admin's own skills covers. Each lists its reference
    files.
    """
    out = []
    for name, folder in sorted(_skill_folders(ctx).items()):
        files = sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*.md"))
        about = knowledge.read_skill_file(folder)[0]
        out.append({"name": name, "description": about, "files": files})
    return out


def read_skill(ctx: RunContext[ToolContext], name: str, path: str = "SKILL.md") -> str:
    """One skill, or one of its reference files.

    Args:
        name: From list_skills.
        path: From that skill's files.
    """
    root = _skill_folders(ctx).get(name)
    if root is None:
        raise ModelRetry("No such skill file; see list_skills")
    root = root.resolve()
    target = (root / path).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        raise ModelRetry("No such skill file; see list_skills")
    return target.read_text("utf-8")


def _picture(path: Path | str) -> BinaryContent:
    path = Path(path)
    kind = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
    return BinaryContent(path.read_bytes(), media_type=kind.get(path.suffix, "image/png"))


def view_model(
    ctx: RunContext[ToolContext],
    asset_id: str,
    version: str,
    views: list[str] | None = None,
    mode: str = "both",
    close: list[list[float]] | None = None,
    clip: str | None = None,
    frames: int | None = None,
) -> list:
    """See a version: front, side, back, three-quarter and close-up views, once in its materials
    and once in plain clay for judging the shape. Each picture reads: top row front,
    three-quarter left, three-quarter right; bottom row right side, back left, close-up of the
    top. The underside is in none of them: ask for it with `views`. If you cannot see images, say
    that you have not looked, and ask the person to.

    Args:
        asset_id: From list_assets.
        version: Like v0001.
        views: Separate large pictures instead: front, back, left, right, top, under, and the
            three-quarters q1 to q4.
        mode: With views or close: matcap (grey, the geometry), colour, or both.
        close: Close-ups, each [x, y, z, size] in millimetres (z up, front -y), optionally with
            azimuth and elevation to look from.
        clip: Show this animation clip as frames side by side, one sheet for each of views
            (front and right unless said), to judge motion. inspect_model lists the clips.
        frames: How many frames of the clip, 2 to 12. Given without clip: the first clip.
    """
    try:
        if clip or frames:
            out = assets.check_version(
                _project(ctx),
                asset_id,
                version,
                "frames",
                options_in={"clip": clip, "frames": frames, "views": views, "mode": mode},
            )
            return [out["report"], *(_picture(p) for p in out["images"])]
        if views or close:
            out = assets.check_version(
                _project(ctx),
                asset_id,
                version,
                "closeups",
                options_in={"views": views, "mode": mode, "close": close},
            )
        else:
            out = assets.check_version(_project(ctx), asset_id, version, "views")
    except (ValueError, PipelineError) as exc:
        raise _refused(exc) from None
    return [f"{asset_id} {version}", *(_picture(p) for p in out["images"])]


def view_reference(
    ctx: RunContext[ToolContext], asset_id: str, crop: list[float] | None = None
) -> list:
    """The picture the asset should look like, if the person gave one.

    Args:
        asset_id: From list_assets.
        crop: Only this part, enlarged, with its size in pixels and main colours: left, top,
            right, bottom, each from 0 to 1 from the top left corner.
    """
    if crop:
        try:
            out = assets.look_at_reference(_project(ctx), asset_id, crop)
        except (ValueError, PipelineError) as exc:
            raise _refused(exc) from None
        return [out["report"], _picture(out["image"])]
    path = assets.reference(_project(ctx), asset_id)
    return [_picture(path)] if path else ["This asset has no reference picture."]


def view_note(ctx: RunContext[ToolContext], asset_id: str, note_id: str) -> list:
    """What the person was looking at when they wrote a note.

    Args:
        asset_id: From list_assets.
        note_id: From list_notes.
    """
    paths = [assets.note_shot(_project(ctx), asset_id, note_id, close) for close in (False, True)]
    return [_picture(p) for p in paths if p] or ["That note has no screenshot."]


def read_asset_log(ctx: RunContext[ToolContext], asset_id: str) -> str:
    """The asset's production log. Read it before going on with work on an asset.

    Args:
        asset_id: From list_assets.
    """
    try:
        return assets.read_log(_project(ctx), asset_id) or "Nothing has been logged yet."
    except (ValueError, PipelineError) as exc:
        raise _refused(exc) from None


def log_asset(ctx: RunContext[ToolContext], asset_id: str, text: str) -> str:
    """Add to the asset's production log: what was asked, what you assumed, each review round's
    findings, licences, and where the work stands. Entries are only ever added.

    Args:
        asset_id: From list_assets.
        text: Markdown.
    """
    try:
        assets.add_to_log(_project(ctx), asset_id, text)
    except (ValueError, PipelineError) as exc:
        raise _refused(exc) from None
    _record(ctx, "studio.asset.log", asset_id)
    return "Added."


def check_model(
    ctx: RunContext[ToolContext],
    asset_id: str,
    version: str,
    kind: str,
    process: str = "fdm",
    azimuth: float = 0,
    elevation: float = 0,
    height_mm: float | None = None,
    parts: int | None = None,
    brim_mm: float | None = None,
    supports: bool = False,
    against_version: str | None = None,
    slice: bool = False,
    assembly: list[str] | None = None,
) -> list:
    """Measure a version. Changes nothing. Returns the report, then any comparison pictures.

    Args:
        asset_id: From list_assets.
        version: Like v0001.
        kind: uv, print, fidelity (against the reference picture), gltf (the file against the glTF
            standard), or motion (each animation
            clip's feet, floor, self-crossing and loop seam).
        process: For print: fdm or resin.
        azimuth: Fidelity: degrees round the model the picture was taken from; 0 is the front.
        elevation: Fidelity: degrees above level the picture was taken from.
        height_mm: Print: the height it will be printed at.
        parts: Print: how many separate parts there should be.
        brim_mm: Print, with slice: a brim this wide.
        supports: Print, with slice: let the slicer add supports.
        against_version: Print: the version this model was repaired from, to find parts that got
            lost or changed size.
        slice: Print: confirm with PrusaSlicer, if this machine has it.
        assembly: Print: the other parts, each as "asset-id/v0001".
    """
    options = {
        "height_mm": height_mm,
        "parts": parts,
        "brim_mm": brim_mm,
        "supports": supports,
        "against_version": against_version,
        "slice": slice,
        "assembly": assembly,
    }
    try:
        out = assets.check_version(
            _project(ctx), asset_id, version, kind, process, azimuth, elevation, options
        )
    except (ValueError, PipelineError) as exc:
        raise _refused(exc) from None
    images = out.pop("images", [])
    return [out, *(_picture(p) for p in images[:8])]


def inspect_model(ctx: RunContext[ToolContext], asset_id: str, version: str) -> dict:
    """What is in a version, without changing it: each object's size, triangles, open and
    non-manifold edges, separate pieces, UVs and materials; textures; bones, which of them move
    nothing, how far the upper arms are from level; animation clips and frame rate. Use it before
    writing a script, for object and bone names.

    Args:
        asset_id: From list_assets.
        version: Like v0001.
    """
    try:
        return assets.check_version(_project(ctx), asset_id, version, "inspect")["report"]
    except (ValueError, PipelineError) as exc:
        raise _refused(exc) from None


def inspect_project_model(ctx: RunContext[ToolContext], path: str) -> dict:
    """What is in a model file of the project folder, without adding it to the library. The same
    report as inspect_model.

    Args:
        path: From list_project_models.
    """
    try:
        return assets.inspect_project_model(_project(ctx), path)
    except (ValueError, PipelineError) as exc:
        raise _refused(exc) from None


def propose_run(
    ctx: RunContext[ToolContext], asset_id: str, pipeline: str, params: dict[str, Any]
) -> dict:
    """Ask to run a pipeline as a new version of an asset, for example rigging or animating a
    character. A person approves it on the asset's page before anything runs: you cannot approve
    it. Files it names must be inside the project. Never uses remote services.

    Concept art is drawn here too, on this machine: run prop-3d-from-brief with a `brief`.

    Args:
        asset_id: From list_assets or create_asset.
        pipeline: From list_pipelines.
        params: Parameter values by name.
    """
    _no_scripts(pipeline)
    try:
        run = assets.ask_run(
            RunStore(ctx.deps.data_dir), _project(ctx), asset_id, pipeline, params, "an agent"
        )
    except (ValueError, PipelineError) as exc:
        raise _refused(exc) from None
    _record(ctx, "studio.asset.run", asset_id)
    return {"run_id": run["id"], "next": "A person approves it on the asset's page."}


def list_project_models(ctx: RunContext[ToolContext]) -> list:
    """GLB, glTF, FBX, OBJ, STL and blend files in the project folder that could become assets."""
    return assets.project_models(_project(ctx))


def search_polyhaven(ctx: RunContext[ToolContext], query: str, type: str = "textures") -> list:
    """Free CC0 scans on polyhaven.com. Download one with get_polyhaven, by its id.

    Args:
        query: Words, like "rusty metal".
        type: textures, models or hdris.
    """
    args = ["polyhaven", "search", f"--type={assets.check(assets.PIPELINE, type, 'type')}"]
    try:
        return run_json(_project(ctx), *args, f"--query={query[:100]}")["results"]
    except PipelineError as exc:
        raise _refused(exc) from None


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
        out = run_json(_project(ctx), "polyhaven", "fetch", *args, timeout=assets.BUILD)
    except PipelineError as exc:
        raise _refused(exc) from None
    _record(ctx, "studio.asset.download", asset_id)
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
        source: sketchfab, polypizza or fab.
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


def update_asset(ctx: RunContext[ToolContext], asset_id: str, changes: dict[str, Any]) -> dict:
    """Change an asset's details: name, category, tags, brief, kind (hero, prop, background),
    target (web, mobile, desktop, print), tier (lightweight, balanced, detailed) or style.
    The target and tier decide what validation warns about.

    Args:
        asset_id: From list_assets.
        changes: Only what changes, like {"target": "web", "tags": ["tavern"]}.
    """
    try:
        out = assets.set_details(_project(ctx), asset_id, changes)
    except (ValueError, PipelineError) as exc:
        raise _refused(exc) from None
    _record(ctx, "studio.asset.update", asset_id)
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
            RunStore(ctx.deps.data_dir), _project(ctx), asset_id, version, variations, copy_notes
        )
    except (ValueError, PipelineError) as exc:
        raise _refused(exc) from None
    _record(ctx, "studio.asset.variations", asset_id)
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
        out = assets.new_batch(_project(ctx), {k: v for k, v in spec.items() if v})
    except (ValueError, PipelineError) as exc:
        raise _refused(exc) from None
    _record(ctx, "studio.batch.create", out["id"])
    return out


def get_batch(ctx: RunContext[ToolContext], batch_id: str | None = None) -> Any:
    """A batch and where each of its assets stands (to do, queued, waiting for you, done, failed),
    or every batch when no id is given. Read it to go on where a batch stopped.

    Args:
        batch_id: From create_batch.
    """
    try:
        if batch_id:
            return assets.batch(_project(ctx), batch_id)
        return assets.batches(_project(ctx))
    except (ValueError, PipelineError) as exc:
        raise _refused(exc) from None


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
            runs, _project(ctx), path, name, category, asset_id, version, note_ids, max_triangles
        )
    except (ValueError, PipelineError) as exc:
        raise _refused(exc) from None
    _record(ctx, "studio.asset.import", out["asset_id"])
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
            _project(ctx),
            asset_id,
            version,
            format,
            formats,
            coupon=coupon,
            max_texture=max_texture,
        )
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
            _project(ctx),
            asset_id,
            version,
            azimuth,
            elevation,
            exclude,
            erase_stencil,
            facing,
        )
    except (ValueError, PipelineError) as exc:
        raise _refused(exc) from None
    _record(ctx, "studio.asset.run", asset_id)
    summary = {"run_id": run["id"], "warnings": run["warnings"]}
    return [summary, *(_picture(p) for p in run["images"])]


def list_team(ctx: RunContext[ToolContext]) -> list:
    """The game team: the specialists there are and what each does. Use it to give tasks a role,
    and to brief a helper of your own.
    """
    found = team.roles(ProjectStore(ctx.deps.data_dir).active())
    return [
        {"name": r.name, "title": r.title, "description": r.description, "lead": r.lead}
        for r in found.values()
    ]


def read_role(ctx: RunContext[ToolContext], name: str) -> str:
    """How one specialist works. Follow it when working as that role, or give it to the helper
    that does.

    Args:
        name: From list_team.
    """
    found = team.roles(ProjectStore(ctx.deps.data_dir).active()).get(name)
    if found is None:
        raise ModelRetry("No such role; see list_team")
    return team.briefing(found)


TOOLS = (
    Tool(studio_project),
    Tool(list_team),
    Tool(read_role),
    Tool(list_skills),
    Tool(read_skill),
    Tool(list_assets),
    Tool(show_asset),
    Tool(list_pipelines),
    Tool(plan_pipeline),
    Tool(list_providers),
    Tool(list_commands),
    Tool(list_runs),
    Tool(read_run_log),
    Tool(read_script_log),
    Tool(list_notes),
    Tool(view_model),
    Tool(view_reference),
    Tool(view_note),
    Tool(check_model),
    Tool(inspect_model),
    Tool(read_asset_log),
    Tool(list_project_models),
    Tool(get_batch),
    Tool(inspect_project_model),
    Tool(search_polyhaven),
    # A download: not `proposes`, so only the chat's Approve card can start it.
    Tool(get_polyhaven, requires_approval=True),
    Tool(search_market),
    # No Approve card (ADR 0011). It runs code, so only who may propose gets it.
    Tool(run_build_script, metadata={"proposes": True, "changes": True}),
    *(
        Tool(f, requires_approval=True, metadata=PROPOSES)
        for f in (
            create_asset,
            get_market_model,
            add_note,
            reply_to_note,
            add_finishes,
            duplicate_model,
            import_project_model,
            export_model,
            project_photo,
            propose_run,
            log_asset,
            update_asset,
            make_variations,
            create_batch,
        )
    ),
    *GAME_TOOLS,
    *PAGE_TOOLS,
    *UI_TOOLS,
    Tool(run_pipeline, requires_approval=True),
    Tool(publish_asset, requires_approval=True),
    Tool(run_command, requires_approval=True),
)
