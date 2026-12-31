"""Pixel Match: the source picture's own pixels, on every surface of the model the picture can see.

Image-to-3D redraws the picture, so faces, text and logos come back as lookalikes. This copies
the real pixels back, using the camera the engine saved. The painting is adapted from
image-to-3dlab (Apache-2.0); see THIRD_PARTY_NOTICES.md.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from tools.core import procs
from tools.core.licensing import LicenceRecord
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput
from tools.core.providers.pixal3d import face_front
from tools.lib.ai_defaults import mlx_venv_python

SCRIPT = Path(__file__).resolve().parents[1] / "ai_scripts" / "pixel_match" / "run.py"
MODULES = ("numpy", "PIL", "scipy", "cv2")


class PixelMatch(Provider):
    order = 680
    id = "pixel-match"
    name = "Pixel Match"
    kind = "python-worker"
    homepage = "https://github.com/Bingeljell/image-to-3dlab"
    install_hint = "pip install numpy pillow scipy opencv-python-headless into ~/.venv/mlx315"
    capabilities = [Capability("mesh.paint-from-photo",
                               "Paint a freshly made model with the pixels of its source picture",
                               inputs={"mesh": "mesh.glb", "cameras": "cameras.json", "picture": "image.png"},
                               outputs={"mesh": "mesh.glb"})]
    requirements = Requirements(min_memory_gb=8, disk_gb=1,
                                evidence="64 s for a 1-million-triangle model on M1 Pro 16 GB")
    licences = [LicenceRecord("Pixel Match (image-to-3dlab)", "not-applicable", code_licence="Apache-2.0",
                              source_url="https://github.com/Bingeljell/image-to-3dlab")]

    def detect(self) -> ProviderStatus:
        py = mlx_venv_python()
        if not Path(py).exists():
            return ProviderStatus(False, missing=[f"AI venv python not found at {py}: {self.install_hint}"])
        code = f"import importlib.util as u; print(','.join(m for m in {MODULES!r} if not u.find_spec(m)))"
        try:
            out = subprocess.run([py, "-c", code], capture_output=True, text=True, timeout=30, check=True).stdout
        except (OSError, subprocess.SubprocessError) as e:
            return ProviderStatus(False, missing=[f"cannot probe the AI venv: {e}"])
        missing = [m for m in out.strip().split(",") if m]
        return ProviderStatus(not missing, "019edc4", str(SCRIPT), missing,
                              message="Pixel Match ready" if not missing else f"missing: {', '.join(missing)}")

    def run(self, ctx: StageContext) -> StageOutput:
        views = ctx.work_dir / "views"
        views.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ctx.inputs["cameras"], views / "transforms.json")
        # The pictures go back under the names the cameras give them: front first, then back.
        frames = json.loads(Path(ctx.inputs["cameras"]).read_text(encoding="utf-8"))["frames"]
        pictures = [ctx.inputs[name] for name in ("picture", "picture_back") if name in ctx.inputs]
        for frame, picture in zip(frames, pictures, strict=True):
            shutil.copy2(picture, views / Path(frame["file_path"]).name)
        out = ctx.work_dir / "painted.glb"
        procs.run([mlx_venv_python(), SCRIPT, ctx.inputs["mesh"], views, out], ctx.log, cwd=ctx.work_dir,
                  timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        if not out.exists():
            raise RuntimeError("Pixel Match wrote no model; see the log")
        face_front(out)   # the input is as the engine wrote it, facing back
        lines = [l.split() for l in ctx.log.read_text(errors="replace").splitlines() if l.startswith("PIXEL_MATCH ")]
        share = next((float(l[2]) for l in reversed(lines) if l[1] == "share"), None)
        outline = next((float(l[4]) for l in reversed(lines) if l[1] == "align"), None)
        return StageOutput({"mesh": out}, kinds={"mesh": "mesh.glb"},
                           metadata={"painted_share": share, "outline_match": outline})


PROVIDERS = (PixelMatch,)
