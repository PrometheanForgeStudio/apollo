"""BiRefNet (ZhengPeng7/BiRefNet): background removal -> RGBA cutout on torch/MPS.

Weights are cached in the Hugging Face hub on first run; inference runs in
~/.venv/mlx315/bin/python (torch + transformers + timm + kornia).
"""

from __future__ import annotations

from pathlib import Path

from tools.core import procs
from tools.core.licensing import LicenceRecord
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput
from tools.lib.ai_defaults import mlx_venv_python


def _mlx_python() -> str:
    return mlx_venv_python()


class BirefNet(Provider):
    order = 210
    id = "birefnet"
    name = "BiRefNet background removal"
    kind = "python-worker"
    homepage = "https://github.com/ZhengPeng7/BiRefNet"
    generative_ai = False
    capabilities = [Capability(
        "image.remove-background",
        "Remove an image's background to an RGBA cutout (BiRefNet, torch/MPS)",
        inputs={"image": "image.png"},
        outputs={"image": "image.png"},
    )]
    requirements = Requirements(
        os=("macos", "linux", "windows"), accelerators=("cpu",),
        min_memory_gb=8, recommended_memory_gb=16, disk_gb=1,
        evidence="BiRefNet README; torch 2.15 on M1 Pro 16 GB loads in ~1.5 s, ~5 s per 1024x1024 image",
    )
    install_hint = ("Install BiRefNet yourself (torch + transformers + timm + kornia into the mlx venv at "
                    "~/.venv/mlx315/bin/python); its weights load from Hugging Face on first run — Apollo never downloads them")
    licences = [
        LicenceRecord("BiRefNet code", "not-applicable", code_licence="MIT",
                      source_url="https://github.com/ZhengPeng7/BiRefNet", verified_on="2026-12-18"),
        LicenceRecord("BiRefNet weights", "commercial-clear", weights_licence="MIT",
                      source_url="https://huggingface.co/ZhengPeng7/BiRefNet", verified_on="2026-12-18"),
    ]

    def install(self, log) -> ProviderStatus:
        """BiRefNet is installed by the operator into its own venv; Apollo never downloads weights."""
        from pathlib import Path as _P
        _P(log).write_text("BiRefNet is not installed by Apollo. Install it yourself: "
                           + self.install_hint + "\n")
        raise RuntimeError("cannot install BiRefNet from Apollo: " + self.install_hint)

    def detect(self) -> ProviderStatus:
        py = _mlx_python()
        if not Path(py).exists():
            return ProviderStatus(False, missing=[f"mlx venv python not found at {py}; install torch/transformers/timm/kornia into it"])
        # Probe the mlx venv itself (packages live there, not in this backend interpreter).
        import subprocess
        code = ("import importlib.util as u; "
                "missing = [m for m in (\"torch\", \"transformers\", \"timm\", \"kornia\") if not u.find_spec(m)]; "
                "print(\",\".join(missing))")
        try:
            out = subprocess.run([py, "-c", code], capture_output=True, text=True, timeout=30).stdout
        except Exception as e:  # noqa: BLE001
            return ProviderStatus(False, "1.0", None, ["cannot probe mlx venv: " + str(e)],
                                  message="cannot probe mlx venv")
        missing = [m for m in out.strip().split(",") if m]
        installed = not missing
        return ProviderStatus(installed, "1.0", None, missing,
                              message="BiRefNet ready" if installed else "; ".join(missing))

    def run(self, ctx: StageContext) -> StageOutput:
        py = _mlx_python()
        script = Path(__file__).resolve().parents[1] / "ai_scripts" / "birefnet_cutout.py"
        inp = ctx.inputs["image"]
        out = ctx.work_dir / "cutout.png"
        procs.run([py, str(script), str(inp), str(out), "--device", "mps", "--size", "1024"],
                  ctx.log, cwd=ctx.work_dir, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        if not out.exists():
            raise RuntimeError("BiRefNet finished but wrote no cutout; see the log")
        return StageOutput({"image": out}, kinds={"image": "image.png"},
                           metadata={"size_in": [None, None]})


PROVIDERS = (BirefNet,)
