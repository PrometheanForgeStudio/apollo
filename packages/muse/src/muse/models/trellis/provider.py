"""TRELLIS.2: one picture of an object -> textured GLB, through the same C++/GGML engine as Pixal3D.

Runs `trellis-cli` directly. `python -m tools.core.pixal3d_setup --trellis` builds the engine and
fetches the weights; this provider never downloads anything. The id stays `trellis-cpp`, which
saved plans know.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from muse.models.pixal3d import install as setup
from hephaestus import procs
from hephaestus.licensing import LicenceRecord
from hephaestus.progress import engine_step
from hephaestus.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput
from muse.models.pixal3d.provider import MATTE_LICENCE, has_alpha

SETUP_HINT = "python -m tools.core.pixal3d_setup --trellis (in packages/pipeline): 6.9 GB of TRELLIS.2 weights"


class Trellis(Provider):
    order = 230
    id = "trellis-cpp"
    progress = staticmethod(engine_step)
    name = "TRELLIS.2"
    kind = "local-process"
    homepage = "https://github.com/microsoft/TRELLIS.2"
    generative_ai = True
    install_hint = SETUP_HINT
    capabilities = [Capability("mesh.generate.from-image",
                               "Textured GLB from one picture of the object (TRELLIS.2, C++/GGML)",
                               inputs={"image": "image.png", "seed": "int"}, outputs={"mesh": "mesh.glb"})]
    requirements = Requirements(os=("macos", "linux", "windows"), accelerators=("metal", "cuda", "rocm"),
                                min_memory_gb=16, recommended_memory_gb=32, disk_gb=10,
                                evidence="Run here on M1 Pro 16 GB: 637 s for one 1024 model, q8 weights")
    licences = [
        LicenceRecord("trellis.cpp / pixal3d.cpp code", "not-applicable", code_licence="MIT",
                      source_url="https://github.com/raven38/pixal3d.cpp", verified_on="2026-12-25"),
        LicenceRecord("TRELLIS.2-4B weights (ilintar/trellis2-gguf, q8)", "commercial-clear", weights_licence="MIT",
                      source_url="https://huggingface.co/microsoft/TRELLIS.2-4B", verified_on="2026-12-18"),
        LicenceRecord("DINOv3 encoder", "conditional", weights_licence="DINOv3 License",
                      conditions=["Show 'Built with DINOv3' and include the DINOv3 licence"],
                      source_url="https://ai.meta.com/resources/models-and-libraries/dinov3-license/",
                      verified_on="2026-12-18"),
    ]

    def detect(self) -> ProviderStatus:
        missing = []
        if not setup.cli_path().is_file():
            missing.append(f"engine not built ({setup.cli_path()}); run {SETUP_HINT}")
        absent = [n for n in setup.TRELLIS_FILES if not (setup.trellis_models_dir() / n).is_file()]
        if absent:
            missing.append(f"weights not found in {setup.trellis_models_dir()}; run {SETUP_HINT}")
        return ProviderStatus(not missing, setup.COMMIT[:7], str(setup.engine_dir()), missing,
                              message="" if missing else "TRELLIS.2 ready")

    def run(self, ctx: StageContext) -> StageOutput:
        status = self.detect()
        if not status.installed:
            raise RuntimeError("; ".join(status.missing))
        image = Path(ctx.inputs["image"]).resolve()
        out = (ctx.work_dir / "trellis.glb").resolve()
        seed = int(ctx.params.get("seed") if ctx.params.get("seed") is not None else 42)
        matte = not has_alpha(image)        # an RGBA picture is taken as already cut out
        argv = [setup.cli_path(), image, out, "--models", setup.trellis_models_dir().resolve(),
                "--seed", str(seed), "--res", "1024", "--webp", "off"]
        if matte:
            argv += ["--bg-removal", "birefnet"]
        env = os.environ.copy()
        for name in ("PIXAL3D_STEPS", "PIXAL3D_SAVE_SHAPE", "PIXAL3D_LOAD_SHAPE"):
            env.pop(name, None)
        if sys.platform == "linux":
            env["LD_LIBRARY_PATH"] = os.pathsep.join(
                filter(None, [str(setup.cli_path().parent), env.get("LD_LIBRARY_PATH")]))
        procs.run(argv, ctx.log, cwd=setup.engine_dir(), env=env, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        if not out.exists():
            raise RuntimeError("TRELLIS.2 finished but wrote no GLB; see the log")
        return StageOutput({"mesh": out}, kinds={"mesh": "mesh.glb"}, model="TRELLIS.2-4B-q8", seed=seed,
                           metadata={"engine_commit": setup.COMMIT, "weights_revision": setup.MATTE_REVISION,
                                     "resolution": 1024, "engine_matting": matte},
                           licences=[MATTE_LICENCE] if matte else [])


__all__ = ["Trellis"]


PROVIDERS = (Trellis,)
