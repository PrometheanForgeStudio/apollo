"""AssetFurnace (Bingeljell/image-to-3dlab): Pixal3D image-to-3D through its C++/GGML runtime.

Calls AssetFurnace's own `scripts/pixal3d_generate.py` with AssetFurnace's own venv, so its
model-folder rules apply. Weights are never downloaded from here: if they are missing the
provider is `not-installed`, with AssetFurnace's setup command shown.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from tools.core import procs
from tools.core.licensing import LicenceRecord
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput
from tools.lib.ai_defaults import assetfurnace_dir, default_ai_env, pixal3d_cli, pixal3d_models_dir


def _venv_python(root: Path) -> Path:
    return root / ".venv" / ("Scripts/python.exe" if sys.platform.startswith("win") else "bin/python")


class Pixal3D(Provider):
    id = "assetfurnace-pixal3d"
    name = "Pixal3D via AssetFurnace"
    kind = "python-worker"
    homepage = "https://github.com/Bingeljell/image-to-3dlab"
    capabilities = [Capability("mesh.generate.from-image",
                               "Textured GLB from one picture of the object (Pixal3D single-view, C++/GGML)",
                               inputs={"image": "image.png", "seed": "int"}, outputs={"mesh": "mesh.glb"})]
    requirements = Requirements(
        os=("macos", "linux", "windows"), accelerators=("metal", "cuda", "rocm"),
        min_memory_gb=16, recommended_memory_gb=32, disk_gb=9,
        evidence="AssetFurnace README (Mac, NVIDIA, AMD Linux+ROCm; 8.4 GB weights; 32 GB Macs recommended). "
                 "Measured here: 511 s on M1 Pro 16 GB, res 1024 (docs/RESEARCH/HARDWARE.md). Windows: 'limited testing'")
    install_hint = ("Install AssetFurnace yourself at https://github.com/Bingeljell/image-to-3dlab, then build Pixal3D "
                    "(python scripts/bootstrap_pixal3d.py) and set APOLLO_ASSETFURNACE_DIR to the repo; "
                    "Apollo never downloads the 8.4 GB weights")
    licences = [
        LicenceRecord("AssetFurnace (image-to-3dlab)", "not-applicable", code_licence="Apache-2.0",
                      source_url="https://github.com/Bingeljell/image-to-3dlab/blob/main/NOTICE", verified_on="2026-12-18"),
        LicenceRecord("Pixal3D code and flow weights (raven38/pixal3d-sv-q8_0-v1)", "commercial-clear",
                      code_licence="MIT", weights_licence="MIT",
                      source_url="https://huggingface.co/raven38/pixal3d-sv-q8_0-v1", verified_on="2026-12-18"),
        LicenceRecord("DINOv3 encoder (bundled)", "conditional", weights_licence="DINOv3 License",
                      conditions=["Show 'Built with DINOv3' and include the DINOv3 licence"],
                      source_url="https://ai.meta.com/resources/models-and-libraries/dinov3-license/",
                      verified_on="2026-12-18"),
    ]

    def install(self, log) -> ProviderStatus:
        """Pixal3D is built from AssetFurnace source by the operator; Apollo never downloads weights."""
        from pathlib import Path as _P
        _P(log).write_text("Pixal3D is not installed by Apollo. Build AssetFurnace/Pixal3D yourself: "
                           + self.install_hint + "\n")
        raise RuntimeError("cannot install Pixal3D from Apollo: " + self.install_hint)

    def detect(self) -> ProviderStatus:
        root = assetfurnace_dir()
        missing = []
        if not root.is_dir():
            return ProviderStatus(False, missing=[f"AssetFurnace not found at {root} (set APOLLO_ASSETFURNACE_DIR)"])
        py = _venv_python(root)
        if not py.exists():
            missing.append(f"AssetFurnace venv missing ({py}); run AssetFurnace's installer")
        if not (root / "scripts" / "pixal3d_generate.py").exists():
            missing.append("scripts/pixal3d_generate.py missing: AssetFurnace too old")
        cli = pixal3d_cli()
        if not (cli.exists() or cli.with_suffix(".exe").exists()):
            missing.append(f"Pixal3D runtime not built ({cli}); AssetFurnace: python scripts/bootstrap_pixal3d.py")
        if not (pixal3d_models_dir() / "pixal3d-models.json").exists():
            missing.append(f"Pixal3D weights not found in {pixal3d_models_dir()} (8.4 GB; ask before downloading)")
        version = None
        try:
            for line in (root / "pyproject.toml").read_text().splitlines():
                if line.strip().startswith("version"):
                    version = line.split("=", 1)[1].strip().strip('"')
                    break
        except OSError:
            pass
        return ProviderStatus(not missing, version, str(root), missing,
                              message="" if missing else f"AssetFurnace {version or '?'}, Pixal3D ready")

    def run(self, ctx: StageContext) -> StageOutput:
        status = self.detect()
        if not status.installed:
            raise RuntimeError("; ".join(status.missing))
        root = assetfurnace_dir()
        seed = int(ctx.params.get("seed") or 42)
        out = ctx.work_dir / "pixal3d.glb"
        procs.run([_venv_python(root), root / "scripts" / "pixal3d_generate.py", ctx.inputs["image"], out,
                   "--seed", str(seed)], ctx.log, cwd=root, env=default_ai_env(),
                  timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        if not out.exists():
            raise RuntimeError("Pixal3D finished but wrote no GLB; see the log")
        metadata: dict = {}
        prov = out.with_suffix(".provenance.json")
        if prov.exists():
            record = json.loads(prov.read_text())
            if record.get("output", {}).get("sha256") != hashlib.sha256(out.read_bytes()).hexdigest():
                raise RuntimeError("AssetFurnace's provenance record does not match the GLB it wrote")
            metadata["assetfurnace_provenance"] = record
        return StageOutput({"mesh": out}, kinds={"mesh": "mesh.glb"}, metadata=metadata,
                           model="pixal3d-sv-q8_0-v1", seed=seed)
