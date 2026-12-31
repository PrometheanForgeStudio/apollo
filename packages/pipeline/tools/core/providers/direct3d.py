"""Direct3D-V3: a cut-out picture and a coarse mesh -> a finer mesh, on Linux with an NVIDIA card.

Set it up with `python -m tools.core.direct3d_setup`; a run downloads nothing. Geometry needs only
MIT weights and the DINOv3 encoder. Its albedo painter renders with nvdiffrast, which is for
non-commercial use, so painting stays off until the person approves that (`tools/core/optin.py`)
and only what was painted is marked with it.
"""

from __future__ import annotations

import re
from pathlib import Path

from tools.core import direct3d_setup as setup
from tools.core import optin, procs
from tools.core.licensing import LicenceRecord
from tools.core.progress import Step
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput
from tools.core.providers.pixal3d import has_alpha

SCRIPT = Path(__file__).resolve().parents[1] / "ai_scripts" / "direct3d" / "refine.py"
RESOLUTIONS = ("512", "1024", "1536")
TARGET_FACES = 500_000      # upstream keeps 2,000,000, which is heavy for the stages that follow

PAINTER = LicenceRecord("nvdiffrast (renders the albedo)", "non-commercial",
                        code_licence="Nvidia Source Code License (1-Way Commercial)",
                        conditions=["Painted with a renderer licensed for research or evaluation only"],
                        source_url=optin.DIRECT3D_TEXTURE.licence_url, verified_on="2026-12-31")


class Direct3DV3(Provider):
    order = 40
    id = "direct3d"
    name = "Direct3D-V3"
    kind = "local-process"
    homepage = "https://github.com/DreamTechAI/Direct3D-V3"
    generative_ai = True
    install_hint = "python -m tools.core.direct3d_setup --yes (about 22 GB of weights; DINOv3 access needed)"
    capabilities = [Capability("mesh.refine.from-image",
                               "A finer mesh from a coarse one and a cut-out picture of it (Direct3D-V3)",
                               inputs={"image": "image.png", "mesh": "mesh.glb", "seed": "int"},
                               outputs={"mesh": "mesh.glb"})]
    requirements = Requirements(os=("linux",), accelerators=("cuda",),
                                evidence="Not run by Apollo. Upstream gives no memory figure")
    licences = [
        LicenceRecord("Direct3D-V3 code", "not-applicable", code_licence="MIT",
                      source_url=homepage, verified_on="2026-12-31"),
        LicenceRecord("Direct3D-V3 1.1 weights (wushuang98)", "commercial-clear", weights_licence="MIT",
                      source_url=f"https://huggingface.co/{setup.WEIGHTS_REPO}", verified_on="2026-12-31"),
        LicenceRecord("DINOv3 encoder", "conditional", weights_licence="DINOv3 License",
                      conditions=["Show 'Built with DINOv3' and include the DINOv3 licence"],
                      source_url="https://ai.meta.com/resources/models-and-libraries/dinov3-license/",
                      verified_on="2026-12-18"),
    ]

    def detect(self) -> ProviderStatus:
        missing = setup.missing()
        return ProviderStatus(not missing, setup.COMMIT[:7], str(setup.engine_dir()), missing,
                              message="" if missing else "Direct3D-V3 ready")

    def progress(self, log: str) -> Step | None:
        found = re.findall(r"(?m)^apollo-progress ([\d.]+) (.+)$", log)
        return Step(min(float(found[-1][0]), 1.0), found[-1][1]) if found else None

    def run(self, ctx: StageContext) -> StageOutput:
        status = self.detect()
        if not status.installed:
            raise RuntimeError("; ".join(status.missing))
        texture = bool(ctx.params.get("texture"))
        if texture and not optin.accepted("direct3d-texture"):
            raise RuntimeError("Direct3D-V3's painting is off: approve its licence warning first")
        if texture and not setup.extra_marker("texture").is_file():
            raise RuntimeError("Direct3D-V3's painter is not installed (Models & tools)")
        resolution = str(ctx.params.get("resolution") or "1024")
        if resolution not in RESOLUTIONS:
            raise RuntimeError(f"resolution is one of {', '.join(RESOLUTIONS)}")
        image, coarse = (Path(ctx.inputs[k]).resolve() for k in ("image", "mesh"))
        colour = Path(ctx.inputs["original"]).resolve() if ctx.inputs.get("original") else image
        for picture in (image, colour) if texture else (image,):
            if not has_alpha(picture):
                raise RuntimeError("Direct3D-V3 needs cut-out pictures (transparent background)")
        seed = int(ctx.params["seed"]) if ctx.params.get("seed") is not None else 2026
        faces = int(ctx.params.get("target_faces") or TARGET_FACES)
        work = ctx.work_dir.resolve()
        out = work / "direct3d.glb"
        argv = [setup.python(), SCRIPT, image, coarse, out, "--code", setup.checkout(), "--model", setup.weights(),
                "--encoder", setup.encoder(), "--resolution", resolution, "--seed", str(seed),
                "--target-faces", str(faces)]
        if texture:
            argv += ["--texture", colour]
        procs.run(argv, ctx.log, cwd=work, env=setup.environment(), timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        if not out.exists():
            raise RuntimeError("Direct3D-V3 finished but wrote no GLB; see the log")
        return StageOutput({"mesh": out}, kinds={"mesh": "mesh.glb"}, model="Direct3D-V3-1.1", seed=seed,
                           licences=[PAINTER] if texture else [],
                           metadata={"code_commit": setup.COMMIT, "revision": setup.WEIGHTS_REVISION,
                                     "resolution": int(resolution), "painted": texture})


__all__ = ["Direct3DV3"]


PROVIDERS = (Direct3DV3,)
