"""The back or the right side of a subject, drawn from its front picture by FLUX.2 Klein in edit mode.

The wording and the grey backdrop are adapted from image-to-3dlab (Apache-2.0, commit 019edc4,
image_to_3dlab/back_view.py), which drew them with Qwen-Image. Runs on cached weights only.
"""

from __future__ import annotations

from pathlib import Path

from tools.core import procs
from tools.core.progress import diffusion_step
from tools.core.providers import Capability, ProviderStatus, StageContext, StageOutput
from tools.core.providers.mflux import MfluxFlux2
from tools.lib.ai_defaults import default_ai_env, mflux_bin, mlx_venv_python

SCRIPT = Path(__file__).resolve().parents[1] / "ai_scripts" / "views.py"
EDIT_BINARY = "mflux-generate-flux2-edit"

# Name only what you want: naming a thing summons it, so no parts are named.
PROMPT = ("The same subject as in the reference image, seen from directly behind: the camera has "
          "moved 180 degrees around it. Same pose, same proportions, same size and same position "
          "in the frame. The view shows the back of exactly the parts that are in the reference "
          "and ends exactly where the reference ends. The outline matches the reference: the same "
          "width at every height, and every part at the same height and the same size as in the "
          "reference. Keep the colours, materials and design consistent with the reference. Flat "
          "even lighting, plain light grey background.")
SIDE_PROMPT = ("The side view from a turnaround sheet of the same subject as in the reference image: seen "
               "exactly from its right side, in strict profile, its front pointing to the right edge of the "
               "picture and its rear to the left edge, its whole length from front to rear visible, nothing of "
               "its front turned to the camera. Same pose, same proportions, same size and same height in the "
               "frame. Keep the colours, materials and design consistent with the reference. Flat even "
               "lighting, plain light grey background.")


def brush_prompt(instruction: str) -> str:
    """What goes in the painted area, set in the picture it belongs to."""
    words = " ".join(str(instruction or "").split())[:500].strip().rstrip(".")
    if not words:
        raise ValueError("say what goes in the painted part")
    # Told only what goes there, FLUX copied the grey patch; told to replace it, it drew (tested here).
    return (f"Replace the flat grey patch with {words}. Keep the style, colours, materials and lighting of the "
            "rest of the picture, and keep everything else unchanged.")


def skin_prompt(instruction: str, side: str) -> str:
    """The change, and everything that must stay: the new paint goes onto the old shape, so a moved
    arm or an added strap paints onto thin air."""
    words = " ".join(str(instruction or "").split())[:500].strip().rstrip(".")
    if not words:
        raise ValueError("say what to change (skin)")
    view = "the back view of the same subject" if side == "back" else "the same subject"
    return (f"Change only this: {words}. This is {view}. Keep everything else exactly the same: the same pose, "
            "the same face, the same proportions, the same parts and shapes, the same position and size in the "
            "frame, the same plain background and the same lighting. Do not add or remove any part.")


class BackView(MfluxFlux2):
    id = "flux2-back-view"
    progress = staticmethod(diffusion_step)
    name = "FLUX.2 Klein views"
    capabilities = [Capability("image.draw-back", "Draw the back of a subject from its front picture",
                               inputs={"image": "image.png", "seed": "int"}, outputs={"image": "image.png"}),
                    Capability("image.recolour", "Change the colours and materials of a subject, keeping its shape",
                               inputs={"image": "image.png", "seed": "int"}, outputs={"image": "image.png"}),
                    Capability("image.brush", "Redraw only the painted part of a picture",
                               inputs={"image": "image.png", "mask": "image.png", "seed": "int"},
                               outputs={"image": "image.png"}),
                    Capability("image.draw-side", "Draw the right side of a subject from its front picture",
                               inputs={"image": "image.png", "seed": "int"}, outputs={"image": "image.png"})]

    def detect(self) -> ProviderStatus:
        exe = mflux_bin(EDIT_BINARY)
        if not Path(exe).exists():
            return ProviderStatus(False, missing=[f"MFLUX edit CLI not found at {exe}; install mflux "
                                                  "into ~/.venv/mlx315/bin"])
        return ProviderStatus(True, "0.23.0", exe, message="FLUX.2 edit ready")

    def run(self, ctx: StageContext) -> StageOutput:
        seed = int(ctx.params.get("seed") or 3)
        if ctx.capability == "image.brush":
            return self._brush(ctx, seed)
        if ctx.capability == "image.recolour":
            return self._recolour(ctx, seed)
        reference = ctx.work_dir / "reference.png"
        side = ctx.capability == "image.draw-side"
        out = ctx.work_dir / ("right.png" if side else "back.png")
        procs.run([mlx_venv_python(), SCRIPT, "grey", ctx.inputs["image"], reference], ctx.log,
                  cwd=ctx.work_dir, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        env = default_ai_env()
        env["HF_HUB_OFFLINE"] = "1"        # never a download from here
        procs.run([mflux_bin(EDIT_BINARY), "--image-paths", reference, "--prompt", SIDE_PROMPT if side else PROMPT, "--seed", str(seed),
                   "--steps", "4", "--output", out], ctx.log, cwd=ctx.work_dir, env=env,
                  timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        if not out.exists():
            raise RuntimeError("the view was not drawn; see the log")
        return StageOutput({"image": out}, kinds={"image": "image.png"}, model="FLUX.2-klein-4B", seed=seed,
                           metadata={"steps": 4})

    def _recolour(self, ctx: StageContext, seed: int) -> StageOutput:
        prompt = skin_prompt(ctx.params.get("instruction"), ctx.params.get("side") or "front")
        reference, out = ctx.work_dir / "reference.png", ctx.work_dir / "skin.png"
        run = {"cwd": ctx.work_dir, "timeout_s": ctx.timeout_s, "cancelled": ctx.cancelled}
        procs.run([mlx_venv_python(), SCRIPT, "grey", ctx.inputs["image"], reference], ctx.log, **run)
        env = default_ai_env()
        env["HF_HUB_OFFLINE"] = "1"
        procs.run([mflux_bin(EDIT_BINARY), "--image-paths", reference, "--prompt", prompt, "--seed", str(seed),
                   "--steps", "4", "--output", out], ctx.log, env=env, **run)
        if not out.exists():
            raise RuntimeError("the new picture was not drawn; see the log")
        return StageOutput({"image": out}, kinds={"image": "image.png"}, model="FLUX.2-klein-4B", seed=seed,
                           metadata={"instruction": ctx.params.get("instruction")})

    def _brush(self, ctx: StageContext, seed: int) -> StageOutput:
        prompt = brush_prompt(ctx.params.get("instruction"))
        picture, mask = ctx.inputs["image"], ctx.inputs["mask"]
        guide, drawn, out = (ctx.work_dir / n for n in ("guide.png", "drawn.png", "brushed.png"))
        run = {"cwd": ctx.work_dir, "timeout_s": ctx.timeout_s, "cancelled": ctx.cancelled}
        procs.run([mlx_venv_python(), SCRIPT, "brush-guide", picture, mask, guide], ctx.log, **run)
        env = default_ai_env()
        env["HF_HUB_OFFLINE"] = "1"
        procs.run([mflux_bin(EDIT_BINARY), "--image-paths", guide, "--prompt", prompt, "--seed", str(seed),
                   "--steps", "8", "--output", drawn], ctx.log, env=env, **run)
        procs.run([mlx_venv_python(), SCRIPT, "brush-paste", picture, mask, drawn, out], ctx.log, **run)
        if not out.exists():
            raise RuntimeError("the brush drew nothing; see the log")
        return StageOutput({"image": out}, kinds={"image": "image.png"}, model="FLUX.2-klein-4B", seed=seed,
                           metadata={"instruction": ctx.params.get("instruction")})
