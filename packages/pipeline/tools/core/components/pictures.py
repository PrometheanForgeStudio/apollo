"""The models that draw and clean pictures."""

from __future__ import annotations

import sys
from pathlib import Path

from tools.core import diffusion, diffusion_setup, faces_setup, layers_setup, lipsync_setup, optin, pbr_setup, segment, video_setup
from tools.core import realesrgan_setup as esrgan_setup
from tools.core import sdcpp_setup
from tools.core.components.model import Component, Recipe, setup_module, used
from tools.core.providers import camera_views, pixelize
from tools.lib.ai_defaults import hf_hub_cache, mlx_venv_python


FLUX = ("black-forest-labs/FLUX.2-klein-4B", "e7b7dc27f91deacad38e78976d1f2b499d76a294",
        ["tokenizer/*", "transformer/*", "text_encoder/*", "vae/*"])
BIREFNET = ("ZhengPeng7/BiRefNet", "ee8863f3d5a45cee9a24359528309b5b8b8ced06", None)
SAM2 = (segment.REPO, segment.REVISION, segment.FILES)
XPIXEL = (pixelize.REPO, pixelize.REVISION, [pixelize.LORA, "README.md"])
SD15 = (diffusion.CONFIG_REPO, diffusion.CONFIG_REVISION, diffusion.CONFIG_FILES)
VIEWS = (camera_views.REPO, camera_views.REVISION, [camera_views.LORA, "README.md"])
HUB = {"camera-views": VIEWS, "flux2-klein": FLUX, "birefnet": BIREFNET, "sam2": SAM2, "xpixel": XPIXEL, "sd15-settings": SD15}   # Hugging Face downloads


def _snapshot(repo: str, revision: str) -> Path:
    return hf_hub_cache() / ("models--" + repo.replace("/", "--")) / "snapshots" / revision


def hub_models() -> list[Component]:
    out = []
    for cid, name, purpose, (repo, revision, _), size, licence, probe, needs in (
            ("flux2-klein", "FLUX.2 klein 4B", "draws concept, back and skin pictures", FLUX, 15.0, "Apache-2.0",
             "transformer/diffusion_pytorch_model.safetensors", []),
            ("birefnet", "BiRefNet", "removes picture backgrounds", BIREFNET, 0.9, "MIT", "model.safetensors", []),
            ("sam2", "SAM 2.1 large", "finds where each animation part sits on a 2D picture", SAM2, 0.9, "Apache-2.0",
             "model.safetensors", []),
            ("xpixel", "XPixel (pixel-art LoRA)", "redraws a picture as true pixel art", XPIXEL, 0.1,
             "CC-BY-SA-4.0 (credit required, share alike)", pixelize.LORA, ["flux2-klein"]),
            ("camera-views", "Camera angles (sprite-sheet LoRA)", "draws an object from four angles", VIEWS, 0.08,
             "Apache-2.0", camera_views.LORA, ["flux2-klein"]),
            ("sd15-settings", "Stable Diffusion 1.5 settings", "what the loading and sampling nodes read a "
             "checkpoint with (bring your own .safetensors)", SD15, 0.002, "CreativeML OpenRAIL-M",
             "unet/config.json", [])):
        folder = _snapshot(repo, revision)
        here = (folder / probe).is_file()
        out.append(Component(cid, name, "model", purpose, licence, f"https://huggingface.co/{repo}", size, here,
                             str(folder), None, ["python-packages", *needs], "" if here else "weights not downloaded",
                             installable=True,
                             hint="Kept in the Hugging Face cache, which other programs share: remove it there."))
    return out


def add_ons() -> list[Component]:
    """LoRAs and ControlNets for the loading and sampling nodes."""
    out = []
    for cid, model in diffusion_setup.MODELS.items():
        here = model.installed()
        out.append(Component(cid, model.name, "model", model.purpose, model.licence, model.source,
                             round(model.size / 1e9, 2), here, str(model.path.parent),
                             round(model.size / 1e9, 2) if here else None, ["python-packages"],
                             "" if here else "not downloaded", installable=not here, removable=here))
    return out


def _add_on(cid: str) -> Recipe:
    return Recipe(setup_module("diffusion_setup", "--model", cid),
                  lambda c, folder: diffusion_setup.remove(diffusion_setup.MODELS[cid]))


def sdcpp() -> list[Component]:
    """FLUX.2 Klein without MLX: offered where MFLUX does not run, and shown once installed."""
    here = sdcpp_setup.installed()
    if sys.platform == "darwin" and not here:
        return []
    return [Component("flux2-sdcpp", "FLUX.2 klein 4B (stable-diffusion.cpp)", "model",
                      "draws concept, back and skin pictures without MLX", "MIT engine, Apache-2.0 weights",
                      "https://github.com/leejet/stable-diffusion.cpp", sdcpp_setup.download_gb(), here,
                      str(sdcpp_setup.folder()), used(sdcpp_setup.folder()), [], "" if here else "not downloaded",
                      installable=not here and sdcpp_setup.build() is not None,
                      removable=sdcpp_setup.weights() is not None,
                      hint="" if here or sdcpp_setup.build() else "No release build for this machine.")]


def qwen() -> Component:
    agreed = optin.accepted("qwen-image")
    here = sdcpp_setup.installed("qwen")
    have = all(sdcpp_setup.path_of(f[3]).is_file() for f in sdcpp_setup.QWEN)
    return Component("qwen-image", "Qwen-Image 2.1", "model", "a second picture model, on stable-diffusion.cpp",
                     "Qwen Research License", optin.QWEN_IMAGE.licence_url, sdcpp_setup.download_gb(model="qwen"),
                     here and bool(agreed), str(sdcpp_setup.folder()), used(sdcpp_setup.folder() / "models"), [],
                     "" if here else "not downloaded",
                     installable=bool(agreed) and not here and sdcpp_setup.build() is not None, removable=have,
                     hint="" if agreed else "Off. Approve the licence before installing.",
                     terms=optin.QWEN_IMAGE.terms, agreed=agreed["country"] if agreed else "")


def esrgan() -> Component:
    here = esrgan_setup.installed()
    return Component("realesrgan", "Real-ESRGAN x4plus", "model", "Upscale 4x, and the head crop for a hero face",
                     "BSD-3-Clause", "https://github.com/xinntao/Real-ESRGAN", 0.07, here, str(esrgan_setup.folder()),
                     used(esrgan_setup.folder()), [], "" if here else "weights not downloaded",
                     installable=not here, removable=esrgan_setup.weights().is_file())


def _download(component_id: str) -> Recipe:
    def command(c: Component) -> list[str]:
        repo, revision, patterns = HUB[component_id]
        code = ("import sys; from huggingface_hub import snapshot_download; "
                f"print(snapshot_download({repo!r}, revision={revision!r}, allow_patterns={patterns!r}))")
        return [mlx_venv_python(), "-u", "-c", code]

    def env(env: dict, location_of) -> None:
        env.pop("HF_HUB_OFFLINE", None)
        env.pop("HF_HOME", None)          # the cache the providers read

    return Recipe(command, env=env)


def _remove_sdcpp(c: Component, folder: Path) -> None:
    if folder != sdcpp_setup.folder().resolve():
        raise RuntimeError(f"{folder} is not the folder Apollo made: not removed")
    sdcpp_setup.remove_weights()             # the weights; the small engine stays


def marigold() -> Component:
    left = pbr_setup.missing()
    here = not left
    return Component("marigold", "Material maps (Marigold)", "model",
                     "estimates a picture's albedo, roughness and metalness", "CreativeML OpenRAIL++-M",
                     f"https://huggingface.co/{pbr_setup.REPO}", pbr_setup.DOWNLOAD_GB, here, str(pbr_setup.snapshot()),
                     used(pbr_setup.snapshot()) if here else None, ["python-env"], ", ".join(left),
                     installable=not here,
                     hint="The weights are in the Hugging Face cache, which other programs share: remove them there.")


def video() -> Component:
    left = video_setup.missing()
    here = not left
    return Component("wan-video", "Video (Wan 2.1 VACE 1.3B)", "model",
                     "draws a video from a description, extends it, fills between pictures, swaps what is in it",
                     "Apache-2.0", f"https://huggingface.co/{video_setup.REPO}", video_setup.DOWNLOAD_GB, here,
                     str(video_setup.snapshot()), used(video_setup.snapshot()) if here else None, ["python-env"],
                     ", ".join(left), installable=not here,
                     hint="The weights are in the Hugging Face cache, which other programs share: remove them there.")


def faces() -> Component:
    left = faces_setup.missing()
    here = not left
    return Component("faces", "Faces (GFPGAN, MediaPipe)", "model", "finds faces and sharpens them",
                     "Apache-2.0, with parts under other terms", "https://github.com/TencentARC/GFPGAN",
                     faces_setup.DOWNLOAD_GB, here, str(faces_setup.folder()),
                     used(faces_setup.folder()) if here else None, ["vision"], ", ".join(left),
                     installable=not here, removable=here)


def lipsync() -> Component:
    left = lipsync_setup.missing()
    here = not left
    return Component("lipsync", "Lipsync (MuseTalk 1.5)", "model", "moves a mouth to speech", "MIT",
                     "https://github.com/TMElyralab/MuseTalk", lipsync_setup.DOWNLOAD_GB, here,
                     str(lipsync_setup.folder()), used(lipsync_setup.folder()) if here else None,
                     ["python-env", "faces"], ", ".join(left), installable=not here, removable=here)


def layers() -> Component:
    left = layers_setup.missing()
    here = not left
    return Component("layers", "Layers (LayerD, LaMa)", "model", "takes a graphic design apart into layers",
                     "Apache-2.0", "https://github.com/CyberAgentAILab/LayerD", layers_setup.DOWNLOAD_GB, here,
                     str(layers_setup.snapshot()), used(layers_setup.snapshot()) if here else None,
                     ["python-env", "vision"], ", ".join(left), installable=not here, removable=here)


RECIPES = {
    "layers": Recipe(setup_module("layers_setup"), lambda c, folder: layers_setup.remove()),
    "marigold": Recipe(setup_module("pbr_setup")),
    "faces": Recipe(setup_module("faces_setup"), lambda c, folder: faces_setup.remove()),
    "lipsync": Recipe(setup_module("lipsync_setup"), lambda c, folder: lipsync_setup.remove()),
    "wan-video": Recipe(setup_module("video_setup")),
    **{component_id: _download(component_id) for component_id in HUB},
    **{component_id: _add_on(component_id) for component_id in diffusion_setup.MODELS},
    "flux2-sdcpp": Recipe(setup_module("sdcpp_setup"), _remove_sdcpp),
    "qwen-image": Recipe(setup_module("sdcpp_setup", "--qwen"), lambda c, folder: sdcpp_setup.remove_weights("qwen")),
    # only the file Apollo downloaded, never its folder
    "realesrgan": Recipe(setup_module("realesrgan_setup"), lambda c, folder: esrgan_setup.weights().unlink()),
}
