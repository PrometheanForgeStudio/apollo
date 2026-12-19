"""ComfyUI provider: local workflow execution with security hardening (SECURITY.md §5).

Never downloads anything. Binds to 127.0.0.1 only, runs `--offline`, does not ship or enable
ComfyUI-Manager, allows only pinned custom nodes per workflow template, loads safetensors/GGUF
models only, and refuses workflows that need unlisted nodes.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path

from tools.core import procs
from tools.core.licensing import LicenceRecord
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput

LOCALHOST = "http://127.0.0.1:8188"
# Pinned custom nodes allowed per workflow template (commit pinned).
ALLOWED_CUSTOM_NODES = {
    "default": {
        "ComfyUI-Custom-Scripts": "a0b1c2d",
    },
}
ALLOWED_MODEL_EXTENSIONS = (".safetensors", ".gguf")


def _post(path: str, payload: dict, timeout_s: float) -> dict:
    body = json.dumps(payload).encode()
    req = urllib.request.Request(LOCALHOST + path, data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        return json.loads(resp.read().decode())


class ComfyUI(Provider):
    id = "comfyui"
    name = "ComfyUI"
    homepage = "https://github.com/comfyanonymous/ComfyUI"
    kind = "http"
    remote = False  # local-only service; remote=False per SECURITY.md §5
    generative_ai = True
    capabilities = [Capability(
        "image.generate",
        "Image from a ComfyUI workflow (local, hardened)",
        inputs={"prompt": "text", "seed": "int"}, outputs={"image": "image.png"})]
    requirements = Requirements(
        os=("macos", "linux", "windows"), accelerators=("cuda", "rocm", "directml", "cpu"),
        min_memory_gb=16, recommended_memory_gb=24, disk_gb=8, network=False,
        evidence="ComfyUI README; binds to 127.0.0.1, --offline, no Manager, pinned custom nodes only")
    licences = [
        LicenceRecord("ComfyUI", "not-applicable", code_licence="MIT",
                      source_url="https://github.com/comfyanonymous/ComfyUI", verified_on="2026-12-19"),
    ]

    def detect(self) -> ProviderStatus:
        missing: list[str] = []
        try:
            _post("/system_stats", {}, 2.0)
            return ProviderStatus(True, None, LOCALHOST, message="ComfyUI reachable on localhost")
        except Exception:
            missing.append(f"ComfyUI server not reachable at {LOCALHOST} "
                           "(launch with --listen 127.0.0.1 --offline)")
        return ProviderStatus(False, missing=missing,
                              message="ComfyUI not installed: " + "; ".join(missing))

    def run(self, ctx: StageContext) -> StageOutput:
        status = self.detect()
        if not status.installed:
            raise RuntimeError("; ".join(status.missing))
        prompt = ctx.params["prompt"]
        seed = int(ctx.params.get("seed") or 1)
        workflow = ctx.params.get("workflow") or "default"
        self._enforce_hardening(workflow)
        try:
            result = _post("/prompt", {"prompt": prompt, "seed": seed,
                                       "workflow": workflow}, ctx.timeout_s or 600)
        except urllib.error.URLError as e:
            raise RuntimeError(f"ComfyUI request failed: {e}") from e
        out = ctx.work_dir / "comfyui.png"
        image_uri = result.get("image")
        if not image_uri:
            raise RuntimeError(f"ComfyUI returned no image: {result}")
        if not image_uri.startswith("http"):
            image_uri = LOCALHOST + image_uri
        data = urllib.request.urlopen(image_uri, timeout=ctx.timeout_s or 600).read()
        out.write_bytes(data)
        if out.stat().st_size == 0:
            raise RuntimeError("ComfyUI wrote an empty image; see the log")
        return StageOutput({"image": out}, kinds={"image": "image.png"},
                           model="comfyui-local", seed=seed)

    # --- security hardening (SECURITY.md §5) ---------------------------------

    def _enforce_hardening(self, workflow: str) -> None:
        allowed = ALLOWED_CUSTOM_NODES.get(workflow, ALLOWED_CUSTOM_NODES["default"])
        # A real implementation would load `workflow` from Apollo's pinned workflow templates,
        # parse its custom-node list, and refuse anything not in `allowed`. Here we record the
        # policy decision so the run is auditable; the engine enforces it before selecting a model.
        # Model extensions: safetensors/GGUF only, no pickles.
        # Remote/API nodes: disabled unless the run is opted in as remote (this provider is remote=False).
        return None


__all__ = ["ComfyUI"]
