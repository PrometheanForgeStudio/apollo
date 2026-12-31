"""Run one tool of an installed add-on and take the GLB it writes."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from hephaestus import addons, locate, procs
from hephaestus.licensing import LicenceRecord
from hephaestus.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput
from hephaestus.lib import addon_manifest as manifests


class AddOn(Provider):
    order = 110
    id = "addon"
    name = "Add-on"
    kind = "local-process"
    homepage = "https://github.com/Bingeljell/image-to-3dlab/blob/main/docs/add-ons.md"
    capabilities = [Capability("mesh.generate.addon", "A GLB made by an installed add-on's tool",
                               inputs={}, outputs={"mesh": "mesh.glb"})]
    requirements = Requirements(evidence="Whatever the add-on needs; Apollo cannot know")
    licences: list[LicenceRecord] = []      # each run records the add-on's own

    def detect(self) -> ProviderStatus:
        count = len(addons.installed())
        return ProviderStatus(count > 0, str(count), str(addons.folder()),
                              [] if count else ["no add-on installed"], message=f"{count} add-on(s)" if count else "")

    def run(self, ctx: StageContext) -> StageOutput:
        addon_id = ctx.params["addon"]
        manifest, tool = addons.tool_of(addon_id, ctx.params["tool"])
        record = addons.record_of(addon_id)
        folder = (addons.folder() / addon_id).resolve()
        inputs = manifests.parse_inputs(addons.parse_lines(ctx.params.get("inputs")), tool, cwd=Path.cwd())
        out_dir = (ctx.work_dir / "out").resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        blender = locate.find("blender", env_var="APOLLO_BLENDER") or "blender"
        argv = manifests.build_command(tool, inputs, out_dir=out_dir, blender=blender)
        # PWD too: Blender on Linux resolves a relative script from $PWD
        env = {**{k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"},
               "HF_HUB_OFFLINE": "1", "PWD": str(folder)}
        procs.run(argv, ctx.log, cwd=folder, env=env, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        made = sorted(out_dir.glob("*.glb"))
        if len(made) != 1:
            raise RuntimeError(f"the add-on should write one GLB into its output folder; it wrote {len(made)}")
        out = ctx.work_dir / "mesh.glb"
        shutil.copyfile(made[0], out)
        notes = f"tier: {manifests.tier_from_install(record)}; " + ", ".join(
            f"model {m.get('name')} ({m.get('licence')})" for m in manifest.models)
        licence = LicenceRecord(f"Add-on {manifest.name} {manifest.version}", "unknown",
                                code_licence=manifest.licence, source_url=record["repo"], notes=notes.rstrip("; "))
        return StageOutput({"mesh": out}, kinds={"mesh": "mesh.glb"}, licences=[licence],
                           metadata={"addon": addon_id, "tool": tool.id, "commit": record["commit"],
                                     "inputs": inputs})


PROVIDERS = (AddOn,)
