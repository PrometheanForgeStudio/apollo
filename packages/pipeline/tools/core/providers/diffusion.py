"""The loading and sampling nodes: the node worker, in the AI environment's Python."""

from __future__ import annotations

import subprocess

from tools.core import diffusion
from tools.core.components.python_env import ai_python
from tools.core.licensing import LicenceRecord
from tools.core.providers import Capability, ProviderStatus, Requirements
from tools.core.providers.node_worker import NodeWorker
from tools.lib.ai_defaults import default_ai_env

PACKAGES = ("torch", "diffusers", "transformers", "safetensors", "PIL")


class Diffusers(NodeWorker):
    id = "diffusers"
    name = "Diffusers (Stable Diffusion 1.x)"
    homepage = "https://github.com/huggingface/diffusers"
    generative_ai = True
    capabilities = [Capability("diffusion.run", "Load a checkpoint and sample pictures from it, node by node")]
    requirements = Requirements(accelerators=("metal", "cuda", "cpu"), min_memory_gb=8,
                                evidence="run on macOS with Metal only; CUDA and CPU are not tried")
    install_hint = ("install the AI Python packages and the Stable Diffusion 1.5 settings in "
                    "Models & tools > Downloads")
    licences = [LicenceRecord("diffusers (code)", "not-applicable", code_licence="Apache-2.0")]

    def detect(self) -> ProviderStatus:
        exe = ai_python()
        missing = [] if exe else ["the AI Python environment"]
        if exe:
            code = f"import importlib.util as u; print(','.join(m for m in {PACKAGES!r} if not u.find_spec(m)))"
            try:
                done = subprocess.run([exe, "-c", code], capture_output=True, text=True, timeout=60, check=True)
                missing = [m for m in done.stdout.strip().split(",") if m]
            except (OSError, subprocess.SubprocessError):
                missing = ["a working AI Python environment"]
        if not diffusion.config_folder():
            missing.append("Stable Diffusion 1.5 settings")
        return ProviderStatus(not missing, missing=missing, location=exe or "")

    def python(self) -> str:
        status = self.detect()
        if not status.installed:
            raise RuntimeError(f"missing: {', '.join(status.missing)}; {self.install_hint}")
        return status.location

    def environment(self) -> dict:
        env = default_ai_env({"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "PYTHONUNBUFFERED": "1",
                              "PYTORCH_ENABLE_MPS_FALLBACK": "1"})
        env.pop("VIRTUAL_ENV", None)
        return env
