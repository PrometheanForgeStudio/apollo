"""trellis.cpp image-to-3D: single image -> textured GLB, run as a local HTTP server.

trellis.cpp (Microsoft/trellis.cpp, MIT) exposes a local HTTP endpoint once its server is
started. Apollo never starts or downloads it: if the server is not reachable (or the binary
is missing) the provider reports `not-installed` with the upstream install instructions.
All traffic stays on localhost; nothing is sent to a remote service.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path

from tools.core import procs
from tools.core.licensing import LicenceRecord
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput

LOCALHOST = "http://127.0.0.1:7860"


def _post(path: str, payload: dict, timeout_s: float) -> dict:
    body = json.dumps(payload).encode()
    req = urllib.request.Request(LOCALHOST + path, data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        return json.loads(resp.read().decode())


def _get(path: str, timeout_s: float) -> dict:
    with urllib.request.urlopen(LOCALHOST + path, timeout=timeout_s) as resp:
        return json.loads(resp.read().decode())


class TrellisCpp(Provider):
    id = "trellis-cpp"
    name = "trellis.cpp"
    homepage = "https://github.com/microsoft/trellis.cpp"
    kind = "http"
    generative_ai = True
    capabilities = [Capability(
        "mesh.generate.from-image",
        "Textured GLB from one picture of the object (trellis.cpp single-view, local HTTP server)",
        inputs={"image": "image.png", "seed": "int"}, outputs={"mesh": "mesh.glb"})]
    requirements = Requirements(
        os=("macos", "linux", "windows"), accelerators=("cuda", "rocm", "vulkan", "metal", "cpu"),
        min_memory_gb=16, recommended_memory_gb=24, disk_gb=17, network=False,
        evidence="trellis.cpp README: ~16.5 GB weights; benchmark on M1 at 512 pending (roadmap D2)")
    install_hint = ("build trellis.cpp from source and start its local HTTP server "
                    "(https://github.com/microsoft/trellis.cpp); Apollo never downloads it")
    licences = [
        LicenceRecord("trellis.cpp", "not-applicable", code_licence="MIT",
                      source_url="https://github.com/microsoft/trellis.cpp", verified_on="2026-12-19"),
    ]

    def detect(self) -> ProviderStatus:
        missing: list[str] = []
        try:
            _get("/health", 1.0)  # localhost; detect() has to stay under 2 s
            return ProviderStatus(True, None, LOCALHOST, message="trellis.cpp server reachable on localhost")
        except Exception:  # server not up yet
            missing.append(f"trellis.cpp server not reachable at {LOCALHOST} "
                           "(start it per the trellis.cpp README)")
        return ProviderStatus(False, missing=missing,
                              message="trellis.cpp not installed: " + "; ".join(missing))

    def install(self, log) -> ProviderStatus:
        """trellis.cpp must be built from source by the user; Apollo never downloads or builds it."""
        from pathlib import Path as _P
        _P(log).write_text("trellis.cpp is not installed by Apollo. Build it from source and start its "
                           "local HTTP server: " + self.install_hint + "\n")
        raise RuntimeError("cannot install trellis.cpp from Apollo: " + self.install_hint)

    def run(self, ctx: StageContext) -> StageOutput:
        status = self.detect()
        if not status.installed:
            raise RuntimeError("; ".join(status.missing))
        image = ctx.inputs["image"]
        seed = int(ctx.params.get("seed") or 1)
        try:
            result = _post("/generate", {"image": str(image), "seed": seed},
                           ctx.timeout_s or 600)
        except urllib.error.URLError as e:
            raise RuntimeError(f"trellis.cpp server request failed: {e}") from e
        out = ctx.work_dir / "trellis.glb"
        glb_uri = result.get("glb") or result.get("output")
        if not glb_uri:
            raise RuntimeError(f"trellis.cpp returned no GLB: {result}")
        # Download the produced GLB from the localhost server into ctx.work_dir.
        data = urllib.request.urlopen(glb_uri, timeout=ctx.timeout_s or 600).read()
        out.write_bytes(data)
        if not out.exists() or out.stat().st_size == 0:
            raise RuntimeError("trellis.cpp wrote an empty GLB; see the log")
        return StageOutput({"mesh": out}, kinds={"mesh": "mesh.glb"},
                           model="trellis.cpp", seed=seed)


__all__ = ["TrellisCpp"]
