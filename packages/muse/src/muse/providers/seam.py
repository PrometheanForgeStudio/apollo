"""Make the two ends of an all-round picture meet, by repainting the join with LaMa."""

from __future__ import annotations

import json

from muse.models.layers import install as layers_setup
from muse.models.vision import install as vision_setup
from hephaestus import procs
from hephaestus.licensing import LicenceRecord
from hephaestus.providers.contract import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput
from muse.models.vision.provider import SCRIPT


class LamaSeam(Provider):
    order = 440
    id = "lama-seam"
    name = "LaMa seam repaint"
    kind = "python-worker"
    homepage = "https://github.com/advimman/lama"
    generative_ai = True
    capabilities = [Capability("image.join-ends", "Make a picture's left and right ends meet",
                               inputs={"image": "image.png"}, outputs={"image": "image.png"})]
    requirements = Requirements(accelerators=("cpu",), min_memory_gb=8, disk_gb=1,
                                evidence="run on an Apple M1 Pro with 16 GB")
    licences = [LicenceRecord("LaMa (ONNX conversion)", "conditional", weights_licence="Apache-2.0",
                              source_url="https://huggingface.co/Carve/LaMa-ONNX", verified_on="2026-12-30",
                              conditions=["The terms of the pictures the original big-lama learned from were not verified"])]

    def detect(self) -> ProviderStatus:
        left = list(vision_setup.missing())
        if not layers_setup.lama().is_file():
            left.append("the LaMa model (download Layers)")
        return ProviderStatus(not left, missing=left,
                              message="ready" if not left else "download Vision and Layers on Models & tools")

    def run(self, ctx: StageContext) -> StageOutput:
        if not self.detect().installed:
            raise RuntimeError("download Vision and Layers on Models & tools")
        from PIL import Image, ImageChops, ImageDraw

        work = ctx.work_dir.resolve()
        with Image.open(ctx.inputs["image"]) as given:
            picture = given.convert("RGB")
        w, h = picture.size
        band = max(16, int(w * float(ctx.params.get("band") or 0.08)))
        # Shifted by half, the two ends lie side by side in the middle. LaMa sees a square, so only
        # the middle square is given to it: the whole picture squeezed to a square would blur.
        turned = ImageChops.offset(picture, w // 2, 0)
        side = min(w, h)
        left, top = (w - side) // 2, (h - side) // 2
        columns = [left, top, left + side, top + side]
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).rectangle((w // 2 - band // 2, 0, w // 2 + band // 2, h), fill=255)
        turned.crop(columns).save(work / "part.png")
        mask.crop(columns).save(work / "mask.png")
        out = work / "out"
        out.mkdir()
        asked = work / "seam.json"
        asked.write_text(json.dumps({"action": "inpaint", "out": str(out), "image": str(work / "part.png"),
                                     "mask": str(work / "mask.png"), "model": str(layers_setup.lama())}),
                         encoding="utf-8")
        procs.run([str(vision_setup.python()), "-I", str(SCRIPT), str(asked)], ctx.log, cwd=work,
                  timeout_s=ctx.timeout_s or 600, cancelled=ctx.cancelled)
        with Image.open(out / "inpainted.png") as painted:
            turned.paste(painted.convert("RGB"), (left, top))
        made = work / "joined.png"
        ImageChops.offset(turned, -(w // 2), 0).save(made)
        return StageOutput({"image": made}, kinds={"image": "image.png"}, model="LaMa")


PROVIDERS = (LamaSeam,)
