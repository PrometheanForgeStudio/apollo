"""Seeing and driving the page the person has open. These change only what is on screen."""

from typing import Any, Literal

from pydantic_ai import BinaryContent, ModelRetry, RunContext, Tool

from prometheus.studio import assets
from prometheus.studio.page import HUB, NoPage, png
from prometheus.studio.pipeline import PipelineError
from prometheus.studio.projects import Project, ProjectStore
from prometheus.tooling import ToolContext

View = Literal["angle", "front", "back", "left", "right", "top", "bottom"]


def _project(ctx: RunContext[ToolContext]) -> Project:
    return ProjectStore(ctx.deps.data_dir).active()


def _send(ctx: RunContext[ToolContext], kind: str, args: dict[str, Any]) -> dict[str, Any]:
    try:
        return HUB.send(_project(ctx).name, kind, {k: v for k, v in args.items() if v is not None})
    except NoPage as exc:
        raise ModelRetry(str(exc)) from None


def _version(ctx: RunContext[ToolContext], asset_id: str, version: str | None) -> str:
    try:
        versions = assets.show(_project(ctx), asset_id)["versions"]
    except (ValueError, PipelineError) as exc:
        raise ModelRetry(str(exc)) from None
    if not versions:
        raise ModelRetry(f"{asset_id} has no version yet")
    if version and version not in versions:
        raise ModelRetry(f"No version {version}. {asset_id} has {', '.join(versions)}")
    return version or versions[-1]


def get_selection(ctx: RunContext[ToolContext]) -> dict:
    """What the person is looking at in the web app now: the page, the asset and version, the
    camera and view settings, the animation, and the spot on the model they clicked last
    (`picked`: point and normal in the model's axes, y up; object and material names). Use it
    when they say "this", "here" or "what I am looking at".
    """
    try:
        return HUB.state(_project(ctx).name)
    except NoPage as exc:
        raise ModelRetry(str(exc)) from None


def get_view_image(ctx: RunContext[ToolContext]) -> list:
    """The 3D view exactly as the person has it on screen, as a picture."""
    out = _send(ctx, "shot", {})
    try:
        data = png(str(out.get("image", "")))
    except NoPage as exc:
        raise ModelRetry(str(exc)) from None
    seen = f"{out.get('asset', '')} {out.get('version', '')}".strip()
    return [seen, BinaryContent(data, media_type="image/png")]


def open_model(ctx: RunContext[ToolContext], asset_id: str, version: str | None = None) -> dict:
    """Open an asset on the person's page.

    Args:
        asset_id: From list_assets.
        version: Like v0001. Leave out for the newest.
    """
    version = _version(ctx, asset_id, version)
    return _send(ctx, "open", {"asset": asset_id, "version": version})


def set_camera(
    ctx: RunContext[ToolContext],
    view: View | None = None,
    azimuth: float | None = None,
    elevation: float | None = None,
    distance: float | None = None,
    target: list[float] | None = None,
) -> dict:
    """Turn the person's camera.

    Args:
        view: A set view. The other values then adjust it.
        azimuth: Degrees round the model; 0 is the front, 90 the model's right side on screen.
        elevation: Degrees above level, -89 to 89.
        distance: How far, in model radii. About 2.6 shows the whole model; 1 is a close-up.
        target: What to look at, [x, y, z] in the model's axes (y up), like picked.point.
    """
    if target is not None and len(target) != 3:
        raise ModelRetry("target is [x, y, z]")
    if distance is not None and not 0.05 <= distance <= 50:
        raise ModelRetry("distance is between 0.05 and 50 model radii")
    args = {
        "view": view,
        "azimuth": azimuth,
        "elevation": elevation,
        "distance": distance,
        "target": target,
    }
    return _send(ctx, "camera", args)


def set_view(
    ctx: RunContext[ToolContext],
    shading: Literal["lit", "unlit", "clay", "normals", "uv", "faces"] | None = None,
    wire: bool | None = None,
    grid: bool | None = None,
    size: bool | None = None,
    bones: bool | None = None,
    finish: str | None = None,
    background: Literal["checker", "dark", "mid", "light"] | None = None,
) -> dict:
    """Change how the model is drawn on the person's page. Only what you pass changes.

    Args:
        shading: faces shows the back of a surface in red.
        wire: Wireframe.
        grid: Floor grid with an arrow to the front.
        size: Size box with its width, height and depth.
        bones: The skeleton.
        finish: A finish's name; "" is the model as it is.
        background: Behind the model.
    """
    args = {
        "shading": shading,
        "wire": wire,
        "grid": grid,
        "size": size,
        "bones": bones,
        "finish": finish,
        "background": background,
    }
    return _send(ctx, "view", args)


def compare(
    ctx: RunContext[ToolContext], against: str, mode: Literal["slider", "side"] = "slider"
) -> dict:
    """Show another version of the open asset beside the one on screen, with one camera.

    Args:
        against: A version like v0001, or "" to stop comparing.
        mode: A divider to drag, or side by side.
    """
    return _send(ctx, "compare", {"against": against, "mode": mode})


def play_clip(
    ctx: RunContext[ToolContext],
    clip: str | None = None,
    playing: bool = True,
    time: float | None = None,
    speed: float | None = None,
) -> dict:
    """Play, pause or seek an animation on the person's page.

    Args:
        clip: Its name. Leave out to keep the one shown.
        playing: False to hold still.
        time: Seconds into the clip.
        speed: 0.25 to 2.
    """
    if speed is not None and not 0.25 <= speed <= 2:
        raise ModelRetry("speed is between 0.25 and 2")
    args = {"clip": clip, "playing": playing, "time": time, "speed": speed}
    return _send(ctx, "clip", args)


def present(ctx: RunContext[ToolContext], on: bool = True) -> dict:
    """Show the model alone over the whole window, or go back.

    Args:
        on: False to leave.
    """
    return _send(ctx, "present", {"on": on})


PAGE_TOOLS = tuple(
    Tool(f)
    for f in (
        get_selection,
        get_view_image,
        open_model,
        set_camera,
        set_view,
        compare,
        play_clip,
        present,
    )
)
