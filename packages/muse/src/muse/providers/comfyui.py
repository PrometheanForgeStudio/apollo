"""ComfyUI provider: an approved workflow runs in the ComfyUI the person installed and started.

Apollo downloads nothing, talks to this computer only, takes safetensors/GGUF models only and no
paid API nodes (SECURITY.md §5).
"""

from __future__ import annotations

from pathlib import Path

from hephaestus import comfy
from hephaestus.comfy import client
from hephaestus.comfy.prepare import prepare
from hephaestus.licensing import LicenceRecord
from hephaestus.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput

_PICTURES = (".png", ".jpg", ".jpeg", ".webp")


def refuse_nodes(classes: list[str]) -> None:
    """ComfyUI has to have every node, and none may call a paid service."""
    for name in classes:
        info = client.node_info(name)
        if info is None:
            raise RuntimeError(f"ComfyUI has no node {name}; install its custom node in ComfyUI")
        if info.get("api_node"):
            raise RuntimeError(f"{name} is a paid API node, which sends your work away; Apollo does not run it")


def picture_of(entry: dict, output: str) -> dict:
    """The file of the node named by `output`, else the first saved picture, else a preview."""
    outputs = entry.get("outputs") or {}
    if output and output not in outputs:
        raise RuntimeError(f"ComfyUI made nothing at node {output}")
    found = [f for nid, node in outputs.items() if not output or nid == output
             for f in node.get("images", []) if str(f.get("filename", "")).lower().endswith(_PICTURES)]
    if not found:
        raise RuntimeError("the ComfyUI workflow made no picture; end it with Save Image")
    return next((f for f in found if f.get("type") == "output"), found[0])


class ComfyUI(Provider):
    order = 530
    id = "comfyui"
    name = "ComfyUI"
    homepage = "https://github.com/Comfy-Org/ComfyUI"
    kind = "http"
    remote = False
    generative_ai = True
    capabilities = [Capability("comfy.run", "Run a ComfyUI workflow",
                               inputs={"prompt": "text", "seed": "int"}, outputs={"image": "image.png"})]
    requirements = Requirements(accelerators=("cpu",),
                                evidence="Apollo only talks to it; what a workflow needs depends on its models")
    install_hint = ("install ComfyUI yourself (https://github.com/Comfy-Org/ComfyUI) and start it on "
                    "127.0.0.1:8188, with --offline and without ComfyUI-Manager; "
                    "Apollo never downloads ComfyUI or models")
    licences = [LicenceRecord("ComfyUI (your own installation)", "not-applicable", code_licence="GPL-3.0",
                              source_url="https://github.com/Comfy-Org/ComfyUI", verified_on="2026-12-29")]

    def detect(self) -> ProviderStatus:
        try:
            system = client.get("/system_stats", timeout_s=1.0).get("system", {})
            return ProviderStatus(True, system.get("comfyui_version"), client.address(),
                                  message="ComfyUI is running")
        except (RuntimeError, ValueError, AttributeError) as e:
            return ProviderStatus(False, missing=[str(e)], message="ComfyUI is not running")

    def run(self, ctx: StageContext) -> StageOutput:
        params = ctx.params
        try:
            workflow = comfy.usable(params["workflow"], params.get("hash"))
            refuse_nodes(workflow.classes)
            given = sorted(n for n in ctx.inputs if n.startswith("image_"))
            prepare(workflow.nodes, params, [""] * len(given))  # what is wrong shows before an upload
            graph = prepare(workflow.nodes, params, [client.upload(Path(ctx.inputs[n])) for n in given])
        except ValueError as e:
            raise RuntimeError(str(e)) from None
        prompt_id = client.queue(graph)
        with open(ctx.log, "a", encoding="utf-8") as log:
            log.write(f"ComfyUI workflow {workflow.name} {workflow.hash[:12]}, run {prompt_id}\n")
        entry = client.wait(prompt_id, ctx.timeout_s or 3600, ctx.cancelled)
        file = picture_of(entry, str(params.get("output") or "").strip())
        out = ctx.work_dir / f"comfy{Path(file['filename']).suffix.lower()}"
        out.write_bytes(client.view(file))
        models = ", ".join(workflow.models)
        return StageOutput(
            {"image": out}, kinds={"image": "image" + out.suffix}, model=models or None,
            seed=params.get("seed"), metadata={"comfy_workflow": workflow.name, "hash": workflow.hash},
            licences=[LicenceRecord(f"Models of ComfyUI workflow {workflow.name}", "unknown",
                                    notes=models or "the workflow names no model file")])


__all__ = ["ComfyUI"]


PROVIDERS = (ComfyUI,)
