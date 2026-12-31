"""The front, back or right side of a subject, drawn from a picture of it by FLUX.2 Klein in edit mode.

The wording and the grey backdrop are adapted from image-to-3dlab (Apache-2.0, commit 019edc4,
image_to_3dlab/back_view.py), which drew them with Qwen-Image. Runs on cached weights only.
"""

from __future__ import annotations

from pathlib import Path

from muse.models.flux import klein
from hephaestus import procs
from hephaestus.progress import diffusion_step
from hephaestus.providers import Capability, ProviderStatus, StageContext, StageOutput
from muse.models.flux.provider import MfluxFlux2
from muse.lib.ai_defaults import mlx_venv_python

SCRIPT = Path(__file__).resolve().parents[1] / "views.py"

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


FRONT_PROMPT = ("The front view from a turnaround sheet of the same subject as in the reference image: the "
                "camera stands directly in front of it, level with its middle, looking straight at its front "
                "face. Flat orthographic elevation: horizontal edges of the front are level, upright edges are "
                "vertical. The whole subject is in the frame. Same parts, same pose, same proportions, same "
                "colours, materials and design as in the reference. Flat even lighting, plain light grey "
                "background.")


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
    order = 690
    id = "flux2-back-view"
    progress = staticmethod(diffusion_step)
    name = "FLUX.2 Klein views"
    capabilities = [Capability("image.draw-front", "Draw a subject straight from the front, from any picture of it",
                               inputs={"image": "image.png", "seed": "int"}, outputs={"image": "image.png"}),
                    Capability("image.draw-back", "Draw the back of a subject from its front picture",
                               inputs={"image": "image.png", "seed": "int"}, outputs={"image": "image.png"}),
                    Capability("image.recolour", "Change the colours and materials of a subject, keeping its shape",
                               inputs={"image": "image.png", "seed": "int"}, outputs={"image": "image.png"}),
                    Capability("image.edit", "Change a picture as an instruction says",
                               inputs={"image": "image.png", "seed": "int"}, outputs={"image": "image.png"}),
                    Capability("image.brush", "Redraw only the painted part of a picture",
                               inputs={"image": "image.png", "mask": "image.png", "seed": "int"},
                               outputs={"image": "image.png"}),
                    Capability("image.draw-side", "Draw the right side of a subject from its front picture",
                               inputs={"image": "image.png", "seed": "int"}, outputs={"image": "image.png"})]

    def detect(self) -> ProviderStatus:
        chosen = klein.engine(edit=True, model=self.model)
        if chosen is None:
            return ProviderStatus(False, missing=[
                "no picture engine that edits: install mflux into ~/.venv/mlx315/bin, or FLUX.2 Klein for "
                "stable-diffusion.cpp from Models & tools"])
        return ProviderStatus(True, "1", chosen, message=f"{self.model_name} edit ready ({chosen})")

    def run(self, ctx: StageContext) -> StageOutput:
        seed = int(ctx.params.get("seed") or 3)
        if ctx.capability == "image.brush":
            return self._brush(ctx, seed)
        if ctx.capability == "image.edit":
            return self._edit(ctx, seed)
        if ctx.capability == "image.recolour":
            return self._recolour(ctx, seed)
        reference = ctx.work_dir / "reference.png"
        name, prompt = {"image.draw-front": ("front.png", FRONT_PROMPT), "image.draw-back": ("back.png", PROMPT),
                        "image.draw-side": ("right.png", SIDE_PROMPT)}[ctx.capability]
        out = ctx.work_dir / name
        procs.run([mlx_venv_python(), SCRIPT, "grey", ctx.inputs["image"], reference], ctx.log,
                  cwd=ctx.work_dir, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        argv, env = klein.command(prompt, seed, self.default_steps, out,
                                  reference=reference, model=self.model)
        procs.run(argv, ctx.log, cwd=ctx.work_dir, env=env,
                  timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        if not out.exists():
            raise RuntimeError("the view was not drawn; see the log")
        return StageOutput({"image": out}, kinds={"image": "image.png"}, model=self.model_name, seed=seed,
                           metadata={"steps": self.default_steps})

    def _recolour(self, ctx: StageContext, seed: int) -> StageOutput:
        prompt = skin_prompt(ctx.params.get("instruction"), ctx.params.get("side") or "front")
        reference, out = ctx.work_dir / "reference.png", ctx.work_dir / "skin.png"
        run = {"cwd": ctx.work_dir, "timeout_s": ctx.timeout_s, "cancelled": ctx.cancelled}
        procs.run([mlx_venv_python(), SCRIPT, "grey", ctx.inputs["image"], reference], ctx.log, **run)
        argv, env = klein.command(prompt, seed, self.default_steps, out, reference=reference, model=self.model)
        procs.run(argv, ctx.log, env=env, **run)
        if not out.exists():
            raise RuntimeError("the new picture was not drawn; see the log")
        return StageOutput({"image": out}, kinds={"image": "image.png"}, model=self.model_name, seed=seed,
                           metadata={"instruction": ctx.params.get("instruction")})

    def _edit(self, ctx: StageContext, seed: int) -> StageOutput:
        prompt = " ".join(str(ctx.params.get("instruction") or "").split())[:500]
        if not prompt:
            raise ValueError("say what to change")
        reference, out = ctx.work_dir / "reference.png", ctx.work_dir / "edited.png"
        run = {"cwd": ctx.work_dir, "timeout_s": ctx.timeout_s, "cancelled": ctx.cancelled}
        procs.run([mlx_venv_python(), SCRIPT, "flat", ctx.inputs["image"], reference], ctx.log, **run)
        width, height = klein._size(reference)  # the picture keeps its shape
        references = [reference]
        for name in sorted(n for n in ctx.inputs if n.startswith("image_")):
            references.append(ctx.work_dir / f"{name}.png")
            procs.run([mlx_venv_python(), SCRIPT, "flat", ctx.inputs[name], references[-1]], ctx.log, **run)
        argv, env = klein.command(prompt, seed, self.default_steps, out, reference=references,
                                  width=width, height=height, model=self.model)
        procs.run(argv, ctx.log, env=env, **run)
        if not out.exists():
            raise RuntimeError("the picture was not changed; see the log")
        return StageOutput({"image": out}, kinds={"image": "image.png"}, model=self.model_name, seed=seed,
                           metadata={"instruction": ctx.params.get("instruction")})

    def _brush(self, ctx: StageContext, seed: int) -> StageOutput:
        prompt = brush_prompt(ctx.params.get("instruction"))
        picture, mask = ctx.inputs["image"], ctx.inputs["mask"]
        guide, drawn, out = (ctx.work_dir / n for n in ("guide.png", "drawn.png", "brushed.png"))
        run = {"cwd": ctx.work_dir, "timeout_s": ctx.timeout_s, "cancelled": ctx.cancelled}
        procs.run([mlx_venv_python(), SCRIPT, "brush-guide", picture, mask, guide], ctx.log, **run)
        argv, env = klein.command(prompt, seed, 8, drawn, reference=guide, model=self.model)
        procs.run(argv, ctx.log, env=env, **run)
        procs.run([mlx_venv_python(), SCRIPT, "brush-paste", picture, mask, drawn, out], ctx.log, **run)
        if not out.exists():
            raise RuntimeError("the brush drew nothing; see the log")
        return StageOutput({"image": out}, kinds={"image": "image.png"}, model=self.model_name, seed=seed,
                           metadata={"instruction": ctx.params.get("instruction")})


PROVIDERS = (BackView,)
