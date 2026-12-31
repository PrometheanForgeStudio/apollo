"""Pictures and models from public Hugging Face Spaces, run on their GPUs, not this machine.

Remote providers: nothing is sent unless the person opts in for the run. Without a token saved in
Apollo, requests are anonymous and share the Space's small free quota, so they can fail for that
reason. Only permissively licensed models are used.
"""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

from hephaestus import gradio
from muse import outputs
from hephaestus.licensing import LicenceRecord
from hephaestus.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput


def has_transparency(path: Path) -> bool:
    """Whether a PNG has any pixel that is not fully opaque."""
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return False
    at, chunks = 8, {}
    while at + 8 <= len(data):
        length, kind = struct.unpack(">I4s", data[at:at + 8])
        chunks[kind] = chunks.get(kind, b"") + data[at + 8:at + 8 + length]
        at += length + 12
    width, height, depth, colour, _, _, interlace = struct.unpack(">IIBBBBB", chunks.get(b"IHDR", bytes(13)))
    if b"tRNS" in chunks:
        return True
    if colour not in (4, 6) or depth != 8 or interlace or width * height > 64_000_000:
        return False
    step = 2 if colour == 4 else 4
    stride = width * step
    raw = zlib.decompressobj().decompress(chunks.get(b"IDAT", b""), (stride + 1) * height)
    above = bytearray(stride)
    for y in range(height):
        start = y * (stride + 1)
        kind, line = raw[start], bytearray(raw[start + 1:start + 1 + stride])
        for i in range(len(line)):   # undo the PNG row filter
            left = line[i - step] if i >= step else 0
            up, corner = above[i], above[i - step] if i >= step else 0
            if kind == 1:
                line[i] = (line[i] + left) & 255
            elif kind == 2:
                line[i] = (line[i] + up) & 255
            elif kind == 3:
                line[i] = (line[i] + (left + up) // 2) & 255
            elif kind == 4:
                guess = left + up - corner
                nearest = min((left, up, corner), key=lambda v: abs(guess - v))
                line[i] = (line[i] + nearest) & 255
        if any(line[i] != 255 for i in range(step - 1, len(line), step)):
            return True
        above = line
    return False


class _Space(Provider):
    kind = "remote"
    remote = True
    generative_ai = True
    requirements = Requirements(
        os=("macos", "linux", "windows"), accelerators=("cpu",), min_memory_gb=2, disk_gb=1, network=True,
        cost="free", uploads_user_data=True,
        evidence="A public Hugging Face Space: your prompt or picture is sent to it")
    install_hint = "Nothing to install. Tick the remote opt-in for a run."

    def detect(self) -> ProviderStatus:
        return ProviderStatus(True, message="Online service (remote, opt-in)")

    def install(self, log) -> ProviderStatus:
        Path(log).write_text("Nothing to install: this runs on Hugging Face.\n")
        return self.detect()


class HfFlux(_Space):
    order = 490
    id = "hf-flux"
    name = "FLUX.1-schnell on Hugging Face"
    homepage = "https://huggingface.co/spaces/black-forest-labs/FLUX.1-schnell"
    capabilities = [Capability("image.generate", "Concept picture from a brief, on a Hugging Face Space",
                               inputs={"prompt": "text", "seed": "int", "width": "int", "height": "int"},
                               outputs={"image": "image.png"})]
    licences = [LicenceRecord("FLUX.1-schnell weights", "commercial-clear", weights_licence="Apache-2.0",
                              source_url="https://huggingface.co/black-forest-labs/FLUX.1-schnell",
                              verified_on="2026-12-26")]

    def run(self, ctx: StageContext) -> StageOutput:
        p = ctx.params
        prompt, seed = str(p["prompt"]), int(p.get("seed") or 0) % 2**31
        space = gradio.Space("black-forest-labs-flux-1-schnell")
        result = space.call("infer", [prompt, seed, False, int(p.get("width") or 512), int(p.get("height") or 512),
                                      min(int(p.get("steps") or 4), 4)],
                            timeout=ctx.timeout_s or 600, cancelled=ctx.cancelled)
        drawn = space.download(result[0], ctx.work_dir / "drawn.webp")
        out = ctx.work_dir / "image.png"
        outputs.to_png(drawn, out, ctx.work_dir)
        return StageOutput({"image": out}, kinds={"image": "image.png"}, model="FLUX.1-schnell", seed=seed,
                           metadata={"endpoint": space.base, "sent": {"prompt": prompt}})


class HfTrellis(_Space):
    """The first TRELLIS, not TRELLIS.2: TRELLIS.2's Space reserves more GPU time per call (240 s)
    than someone without an account is given in a day (120 s)."""

    order = 500
    id = "hf-trellis"
    name = "TRELLIS on Hugging Face"
    homepage = "https://huggingface.co/spaces/trellis-community/TRELLIS"
    capabilities = [Capability("mesh.generate.from-image", "Textured model from one cut-out picture, on a "
                               "Hugging Face Space", inputs={"image": "image.png", "seed": "int"},
                               outputs={"mesh": "mesh.glb"})]
    licences = [LicenceRecord(
        "TRELLIS-image-large weights", "conditional", weights_licence="MIT",
        source_url="https://huggingface.co/JeffreyXiang/TRELLIS-image-large", verified_on="2026-12-26",
        conditions=["The Space bakes textures with NVIDIA's nvdiffrast, whose own licence is "
                    "non-commercial: read it before shipping a model made this way"])]

    def run(self, ctx: StageContext) -> StageOutput:
        image = ctx.inputs["image"]
        # A picture with a transparent background is used as it is: the Space removes nothing.
        if not has_transparency(image):
            raise RuntimeError(
                "send a cut-out: a PNG with a transparent background (install BiRefNet to cut it out here)")
        seed = int(ctx.params.get("seed") or 0) % 2**31
        space = gradio.Space("trellis-community-trellis")
        sent = space.upload(image)
        space.call("start_session", [], timeout=60, cancelled=ctx.cancelled)
        prepared = space.call("preprocess_image", [sent], timeout=300, cancelled=ctx.cancelled)[0]
        result = space.call(
            "generate_and_extract_glb",
            [{"path": prepared["path"], "meta": {"_type": "gradio.FileData"}}, [], None, seed,
             7.5, 12, 3.0, 12, "stochastic", 0.95, 1024],
            timeout=ctx.timeout_s or 900, cancelled=ctx.cancelled)
        out = space.download(result[-1], ctx.work_dir / "mesh.glb")     # video, viewer, download
        if out.read_bytes()[:4] != b"glTF":
            raise RuntimeError("the Space did not return a GLB")
        return StageOutput({"mesh": out}, kinds={"mesh": "mesh.glb"}, model="TRELLIS-image-large", seed=seed,
                           metadata={"endpoint": space.base, "sent": {"picture": image.name}})


PROVIDERS = (HfFlux, HfTrellis)
