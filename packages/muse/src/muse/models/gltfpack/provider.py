"""Smaller copies of finished models, with meshoptimizer's gltfpack."""

from __future__ import annotations

import json

from muse.models.gltfpack import install as gltfpack_setup
from hephaestus import procs
from hephaestus.licensing import LicenceRecord
from hephaestus.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput


def compress(exe: str, sources: dict, ctx: StageContext) -> tuple[dict, dict, bool]:
    """A .web.glb of each source in the work folder: (files, sizes, whether textures became WebP)."""
    artifacts, sizes, webp = {}, {}, True
    for name, source in sorted(sources.items()):
        out = ctx.work_dir / f"{name}.web.glb"
        # -cc: meshopt compression; -kn: keep named nodes, so bones and props stay addressable.
        args = [exe, "-i", source, "-o", out, "-cc", "-kn"]
        if webp:
            try:
                procs.run([*args, "-tw"], ctx.log, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
            except procs.ProcessFailed:
                webp = False    # the npm build of gltfpack cannot write WebP
        if not webp:
            procs.run(args, ctx.log, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        artifacts[name] = out
        sizes[name] = {"before": source.stat().st_size, "after": out.stat().st_size}
    return artifacts, sizes, webp


class Gltfpack(Provider):
    order = 720
    id = "gltfpack"
    name = "gltfpack compression"
    kind = "local-process"
    homepage = "https://github.com/zeux/meshoptimizer"
    install_hint = "Install gltfpack from Models & tools"
    capabilities = [Capability("mesh.compress", "Compressed copies of finished models, for the web",
                               inputs={"mesh": "mesh.glb"}, outputs={"mesh": "mesh.glb", "report": "report.json"})]
    requirements = Requirements(min_memory_gb=2, disk_gb=1, evidence="a few seconds per model on CPU")
    licences = [LicenceRecord("gltfpack (meshoptimizer)", "not-applicable", code_licence="MIT",
                              source_url="https://github.com/zeux/meshoptimizer/blob/master/LICENSE.md",
                              verified_on="2026-12-26")]

    def detect(self) -> ProviderStatus:
        exe = gltfpack_setup.executable()
        return ProviderStatus(bool(exe), location=exe,
                              missing=[] if exe else ["gltfpack not found: " + self.install_hint])

    def run(self, ctx: StageContext) -> StageOutput:
        status = self.detect()
        if not status.installed:
            raise RuntimeError("; ".join(status.missing))
        artifacts, sizes, webp = compress(status.location, ctx.inputs, ctx)
        report = ctx.work_dir / "web.json"
        report.write_text(json.dumps({"webp_textures": webp, "needs": [
            "KHR_mesh_quantization", "EXT_meshopt_compression", *(["EXT_texture_webp"] if webp else [])],
            "bytes": sizes}, indent=2), encoding="utf-8")
        return StageOutput({**artifacts, "report": report},
                           kinds={**{k: "mesh.glb" for k in artifacts}, "report": "report.json"},
                           metadata={"webp_textures": webp})


PROVIDERS = (Gltfpack,)
