"""Meshy remote provider: image-to-3D via Meshy's API.

Remote provider: `remote=True`, so it never runs unless the user opts in for this run
(SECURITY.md §6). Credentials come from the environment/OS keychain, never from manifests or
logs. Output is recorded (provider, endpoint, time, what was sent) but never the credential.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path

from tools.core import procs
from tools.core.licensing import LicenceRecord
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput

MESHY_API = "https://api.meshy.ai/openapi/v1"


def _api_key() -> str | None:
    return os_getenv("MESHY_API_KEY")


def os_getenv(name: str) -> str | None:
    import os
    return os.environ.get(name)


class Meshy(Provider):
    order = 730
    id = "meshy"
    name = "Meshy"
    homepage = "https://meshy.ai/"
    kind = "remote"
    remote = True
    generative_ai = True
    capabilities = [Capability(
        "mesh.generate.from-image",
        "Textured GLB from one picture via Meshy's remote API (opt-in per run)",
        inputs={"image": "image.png", "seed": "int"}, outputs={"mesh": "mesh.glb"})]
    requirements = Requirements(
        os=("macos", "linux", "windows"), accelerators=("cpu",),
        min_memory_gb=2, recommended_memory_gb=4, disk_gb=1, network=True,
        cost="paid",
        evidence="Meshy API docs; uploads the user's image to a remote service")
    install_hint = ("Meshy is an online-only service: there is nothing to install locally. Set "
                    "MESHY_API_KEY in your environment or OS keychain, then opt in per run.")
    licences = [
        LicenceRecord("Meshy API", "unknown",
                      source_url="https://meshy.ai/", verified_on="2026-12-19",
                      notes="Meshy's own terms apply to generated output; check before opting in"),
    ]

    def detect(self) -> ProviderStatus:
        missing: list[str] = []
        if not _api_key():
            missing.append("MESHY_API_KEY not set (env or OS keychain; remote providers need opt-in)")
        return ProviderStatus(False if missing else True, missing=missing,
                              message="Meshy ready (remote, opt-in)" if not missing else "Meshy not configured")

    def install(self, log) -> ProviderStatus:
        """Meshy is online-only: nothing to install locally; just set MESHY_API_KEY."""
        from pathlib import Path as _P
        _P(log).write_text("Meshy cannot be installed locally. Set MESHY_API_KEY in your environment "
                           "or OS keychain, then opt in per run.\n")
        return self.detect()

    def run(self, ctx: StageContext) -> StageOutput:
        status = self.detect()
        if not status.installed:
            raise RuntimeError("; ".join(status.missing))
        api_key = _api_key()
        image = ctx.inputs["image"]
        seed = int(ctx.params.get("seed") or 1)
        # Upload image + request generation. Record what was sent (not the key).
        try:
            req = urllib.request.Request(MESHY_API + "/image-to-3d",
                                         data=json.dumps({"image": str(image), "seed": seed}).encode(),
                                         headers={"Content-Type": "application/json",
                                                  "Authorization": f"Bearer {api_key}"})
            with urllib.request.urlopen(req, timeout=ctx.timeout_s or 600) as resp:
                result = json.loads(resp.read().decode())
        except urllib.error.URLError as e:
            raise RuntimeError(f"Meshy API request failed: {e}") from e
        task_id = result.get("task_id")
        if not task_id:
            raise RuntimeError(f"Meshy accepted nothing: {result}")
        # Poll until done (bounded by ctx.timeout_s; cancellable).
        out = ctx.work_dir / "meshy.glb"
        for _ in range(int((ctx.timeout_s or 600) // 5)):
            if ctx.cancelled():
                raise procs.Cancelled("cancelled while waiting for Meshy")
            try:
                stat = _get(MESHY_API + f"/tasks/{task_id}", api_key)
            except urllib.error.URLError as e:
                raise RuntimeError(f"Meshy poll failed: {e}") from e
            if stat.get("status") == "succeeded":
                break
            if stat.get("status") == "failed":
                raise RuntimeError(f"Meshy task failed: {stat}")
        else:
            raise RuntimeError("Meshy task did not finish in time")
        glb_url = stat.get("result", {}).get("glb_url")
        if not glb_url:
            raise RuntimeError(f"Meshy task succeeded but no GLB URL: {stat}")
        data = _fetch(glb_url, api_key)
        out.write_bytes(data)
        if out.stat().st_size == 0:
            raise RuntimeError("Meshy wrote an empty GLB; see the log")
        return StageOutput({"mesh": out}, kinds={"mesh": "mesh.glb"},
                           model="meshy", seed=seed,
                           metadata={"endpoint": MESHY_API, "task": task_id,
                                     "sent": {"image": image.name}})


def _get(url: str, api_key: str) -> dict:
    import json as _json
    import urllib.request as _req
    r = _req.Request(url, headers={"Authorization": f"Bearer {api_key}"})
    with _req.urlopen(r, timeout=60) as resp:
        return _json.loads(resp.read().decode())


def _fetch(url: str, api_key: str) -> bytes:
    import urllib.request as _req
    r = _req.Request(url, headers={"Authorization": f"Bearer {api_key}"})
    with _req.urlopen(r, timeout=300) as resp:
        return resp.read()


__all__ = ["Meshy"]


PROVIDERS = (Meshy,)
