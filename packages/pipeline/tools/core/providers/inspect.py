"""Measure a GLB with the stdlib reader (tools/core/glb/). Always available."""

from __future__ import annotations

import json

from tools.core import glb
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput


class GltfInspector(Provider):
    order = 150
    id = "gltf-inspect"
    name = "GLB inspector (built in)"
    kind = "local-process"
    homepage = "docs/ASSET_QUALITY.md"
    capabilities = [Capability("mesh.inspect", "Counts, bounds, materials, textures, skins and structural errors of a GLB",
                               inputs={"mesh": "mesh.glb"}, outputs={"report": "report.json"})]
    requirements = Requirements(evidence="pure Python")
    licences = []

    def detect(self) -> ProviderStatus:
        return ProviderStatus(True, version="1", message="built in")

    def run(self, ctx: StageContext) -> StageOutput:
        report = glb.read(ctx.inputs["mesh"])
        out = ctx.work_dir / "inspection.json"
        out.write_text(json.dumps(report.to_dict(), indent=2))
        return StageOutput({"report": out}, kinds={"report": "report.json"},
                           metadata={"triangles": report.triangles, "size": report.size, "errors": len(report.errors)})


PROVIDERS = (GltfInspector,)
