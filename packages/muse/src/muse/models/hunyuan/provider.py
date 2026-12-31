"""Hunyuan3D: one cut-out picture -> textured GLB. Off until opted into.

2.0 through an MLX port on Apple Silicon; Tencent's own 2.1 on Linux with an NVIDIA or AMD card.

Two processes, one after the other so the first one's memory is free for the second: the shape
model, then the port's own PBR paint script. Tencent's licence excludes the EU, the UK and South
Korea, so the provider is unusable until the person at this machine says they are elsewhere
(`tools/core/optin.py`), and everything it makes is marked territory-restricted.
"""

from __future__ import annotations

import os
from pathlib import Path

from muse.models.hunyuan import install_linux as official
from muse.models.hunyuan import install as setup
from hephaestus import optin, procs
from muse.models.realesrgan import install as realesrgan_setup
from hephaestus.licensing import LicenceRecord
from hephaestus.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput
from muse.models.pixal3d.provider import has_alpha

SHAPE_SCRIPT = Path(__file__).resolve().parent / "shape.py"
OFFICIAL_SCRIPT = SHAPE_SCRIPT.with_name("generate_official.py")
CONDITION = ("Not licensed in the European Union, the United Kingdom or South Korea: do not use or distribute "
             "this model, or anything made with it, there")


class Hunyuan3D(Provider):
    order = 70
    id = "hunyuan3d"
    name = "Hunyuan3D"
    kind = "local-process"
    homepage = "https://github.com/Tencent/Hunyuan3D-2"
    generative_ai = True
    opt_in = optin.HUNYUAN3D.id
    install_hint = "agree to the licence, then python -m tools.core.hunyuan_setup --yes (about 14 GB)"
    capabilities = [Capability("mesh.generate.from-image",
                               "Textured PBR GLB from one cut-out picture (Hunyuan3D)",
                               inputs={"image": "image.png", "seed": "int"}, outputs={"mesh": "mesh.glb"})]
    requirements = Requirements(os=("macos", "linux"), accelerators=("metal", "cuda", "rocm"), min_memory_gb=16,
                                recommended_memory_gb=32, disk_gb=30,
                                evidence="Not run by Apollo. image-to-3dlab reports about 10 GB for the Mac paint "
                                         "step, and 21 GB of GPU memory for 2.1 on Linux")
    licences = [
        LicenceRecord("Hunyuan3D-MLX code (ZimengXiong)", "not-applicable", code_licence="MIT",
                      source_url="https://github.com/ZimengXiong/Hunyuan3D-MLX"),
        LicenceRecord("Hunyuan3D 2.0 shape and 2.1 paint weights (Tencent)", "territory-restricted",
                      weights_licence="Tencent Hunyuan Community License",
                      output_terms="Outputs may not be used or distributed outside the licensed territory",
                      source_url=optin.HUNYUAN3D.licence_url, verified_on="2026-12-25",
                      conditions=[CONDITION, "Follow Tencent's acceptable use policy, which includes saying "
                                             "that public content is machine generated"],
                      notes="The 2.0 licence text was read; the 2.1 paint weights' licence has the same "
                            "territory"),
    ]

    def detect(self) -> ProviderStatus:
        missing = setup.missing()
        if not optin.accepted(self.opt_in):
            missing = ["off until you agree to its licence", *missing]
        return ProviderStatus(not missing, setup.SOURCE_COMMIT[:7], str(setup.engine_dir()), missing,
                              message="" if missing else "Hunyuan3D ready")

    def run(self, ctx: StageContext) -> StageOutput:
        agreed = optin.accepted(self.opt_in)
        if not agreed:
            raise RuntimeError("Hunyuan3D is off: agree to its licence first")
        status = self.detect()
        if not status.installed:
            raise RuntimeError("; ".join(status.missing))
        image = Path(ctx.inputs["image"]).resolve()
        if not has_alpha(image):
            raise RuntimeError("Hunyuan3D needs a cut-out picture (transparent background)")
        work = ctx.work_dir.resolve()
        seed = int(ctx.params.get("seed") if ctx.params.get("seed") is not None else 42)
        if setup.linux():
            out = work / "hunyuan.glb"
            procs.run([official.python(), OFFICIAL_SCRIPT, image, out, "--code", official.checkout(),
                       "--upscaler", realesrgan_setup.weights(), "--seed", str(seed)],
                      ctx.log, cwd=work, env=official.environment(), timeout_s=ctx.timeout_s,
                      cancelled=ctx.cancelled)
            if not out.exists():
                raise RuntimeError("Hunyuan3D finished but wrote no GLB; see the log")
            return StageOutput({"mesh": out}, kinds={"mesh": "mesh.glb"}, model="Hunyuan3D-2.1", seed=seed,
                               metadata={"code_commit": official.COMMIT, "revision": official.HUNYUAN_REVISION,
                                         "opted_in": agreed})
        env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}
        env.update(PYTHONUNBUFFERED="1", HF_HUB_OFFLINE="1")     # a run never downloads
        shape = work / "shape.obj"
        procs.run([setup.python("shape"), SHAPE_SCRIPT, image, shape, "--code", setup.code_dir("shape"),
                   "--weights", setup.shape_weights(), "--seed", str(seed)],
                  ctx.log, cwd=work, env=env, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        painted = work / "paint"
        env.update(PAINT_MESH=str(shape), PAINT_IMG=str(image), PAINT_OUT=str(painted), PAINT_SEED=str(seed),
                   PAINT_RES="512", PAINT_STEPS="15", PAINT_TEX="4096")
        paint = setup.code_dir("paint")
        procs.run([setup.python("paint"), paint / "scripts" / "run_paint_pbr.py"], ctx.log, cwd=paint, env=env,
                  timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        out = painted / "textured_mesh_pbr.glb"
        if not out.exists():
            raise RuntimeError("Hunyuan3D finished but wrote no GLB; see the log")
        return StageOutput({"mesh": out}, kinds={"mesh": "mesh.glb"}, model="Hunyuan3D-2.0", seed=seed,
                           metadata={"code_commit": setup.SOURCE_COMMIT, "shape_revision": setup.SHAPE_REVISION,
                                     "paint_revision": setup.PAINT_REVISION, "opted_in": agreed})


__all__ = ["Hunyuan3D"]


PROVIDERS = (Hunyuan3D,)
