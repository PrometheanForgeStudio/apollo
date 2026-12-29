"""Looking at a model, measuring it, and the notes on it."""

from pydantic_ai import RunContext

from prometheus.studio import assets
from prometheus.studio.agent_context import active_project, audit_call
from prometheus.studio.pipeline import PipelineError
from prometheus.studio.tools.common import picture, refused
from prometheus.tooling import ToolContext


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
                active_project(ctx),
                asset_id,
                version,
                "frames",
                options_in={"clip": clip, "frames": frames, "views": views, "mode": mode},
            )
            return [out["report"], *(picture(p) for p in out["images"])]
        if views or close:
            out = assets.check_version(
                active_project(ctx),
                asset_id,
                version,
                "closeups",
                options_in={"views": views, "mode": mode, "close": close},
            )
        else:
            out = assets.check_version(active_project(ctx), asset_id, version, "views")
    except (ValueError, PipelineError) as exc:
        raise refused(exc) from None
    return [f"{asset_id} {version}", *(picture(p) for p in out["images"])]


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
            out = assets.look_at_reference(active_project(ctx), asset_id, crop)
        except (ValueError, PipelineError) as exc:
            raise refused(exc) from None
        return [out["report"], picture(out["image"])]
    path = assets.reference(active_project(ctx), asset_id)
    return [picture(path)] if path else ["This asset has no reference picture."]


def view_note(ctx: RunContext[ToolContext], asset_id: str, note_id: str) -> list:
    """What the person was looking at when they wrote a note.

    Args:
        asset_id: From list_assets.
        note_id: From list_notes.
    """
    paths = [
        assets.note_shot(active_project(ctx), asset_id, note_id, close) for close in (False, True)
    ]
    return [picture(p) for p in paths if p] or ["That note has no screenshot."]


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
            active_project(ctx), asset_id, version, kind, process, azimuth, elevation, options
        )
    except (ValueError, PipelineError) as exc:
        raise refused(exc) from None
    images = out.pop("images", [])
    return [out, *(picture(p) for p in images[:8])]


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
        return assets.check_version(active_project(ctx), asset_id, version, "inspect")["report"]
    except (ValueError, PipelineError) as exc:
        raise refused(exc) from None


def inspect_project_model(ctx: RunContext[ToolContext], path: str) -> dict:
    """What is in a model file of the project folder, without adding it to the library. The same
    report as inspect_model.

    Args:
        path: From list_project_models.
    """
    try:
        return assets.inspect_project_model(active_project(ctx), path)
    except (ValueError, PipelineError) as exc:
        raise refused(exc) from None


def list_notes(ctx: RunContext[ToolContext], asset_id: str) -> list:
    """The change requests a person pinned on an asset. `state` is open, waiting (a change is
    queued or waits for approval), changed (made, not yet accepted), done or declined.
    `last_error` says why the newest try failed: fix it with run_build_script and import it again.
    `point_blender` is the pinned spot in Blender's axes (z up), in metres.

    Args:
        asset_id: From list_assets.
    """
    return assets.notes(active_project(ctx), asset_id)


def reply_to_note(ctx: RunContext[ToolContext], asset_id: str, note_id: str, text: str) -> dict:
    """Answer on a note's thread, for example with a question or what was changed.

    Args:
        asset_id: From list_assets.
        note_id: From list_notes.
        text: The reply.
    """
    note = assets.reply_note(active_project(ctx), asset_id, note_id, text, "assistant")
    audit_call(ctx, "studio.note.reply", asset_id)
    return note


def add_note(ctx: RunContext[ToolContext], asset_id: str, version: str, text: str) -> dict:
    """Write down something wrong with a version, for example what a review found.

    Args:
        asset_id: From list_assets.
        version: Like v0001.
        text: What is wrong.
    """
    note = assets.add_note(active_project(ctx), asset_id, version, text, None, "assistant")
    audit_call(ctx, "studio.note.add", asset_id)
    return note
