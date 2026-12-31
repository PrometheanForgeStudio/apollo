"""AI models whose licence does not allow a game sold in Europe: a warning the person approves.

Licences read from each model's Hugging Face page on 2026-12-16. This list only
flags known bad models: a model that is not here has not been approved, so check
its licence and record it in docs/07-production/asset-register.md.
"""

import re

BLOCKED_MODELS = (
    (r"musicgen", "MusicGen is CC-BY-NC 4.0"),
    (r"audiogen", "AudioGen is CC-BY-NC 4.0"),
    (r"audioldm2", "AudioLDM2 is CC-BY-NC-SA 4.0"),
    (r"foley-?gen", "no public FoleyGen model was found, so its licence is unknown"),
    (r"qwen-?(image-?)?(edit-?)?2\.1", "Qwen-Image-2.1 is under the Qwen Research License"),
    (r"flux(\.?1)?-?dev|^dev$", "FLUX.1-dev is under a non-commercial licence"),
    (r"flux\.?2?-?klein-?(base-?)?9b", "FLUX.2 klein 9B is under a non-commercial licence (4B is Apache-2.0)"),
    (r"hunyuan", "Tencent's Hunyuan licence does not cover the EU, the UK or South Korea"),
    (r"sdxl-?turbo", "SDXL Turbo is under Stability AI's non-commercial licence"),
    (r"bria|rmbg-?2", "BRIA RMBG-2.0 is CC BY-NC 4.0 (non-commercial); rembg defaults to it"),
    (r"hy.motion", "HY-Motion excludes commercial use"),
    (r"audiox", "AudioX weights are non-commercial"),
    (r"tango", "TangoFlux is non-commercial"),
    (r"mmaudio", "MMAudio is non-commercial"),
    (r"woosh", "Woosh is non-commercial"),
    (r"thinksound|think-sound", "ThinkSound is non-commercial"),
    (r"f5-?tts|f5tts", "F5-TTS is non-commercial"),
    (r"xtts", "XTTS-v2 is non-commercial / no commercial grant"),
    (r"higgs", "Higgs Audio v3 is non-commercial"),
    (r"vibevoice", "VibeVoice is non-commercial"),
    (r"indextts|index-tts", "IndexTTS2 is non-commercial"),
    (r"yue", "YuE / YuE2 output permission is for individuals only"),
    (r"momask", "MoMask is trained on AMASS, which forbids commercial model training"),
    (r"motiongpt", "MotionGPT is trained on AMASS, which forbids commercial model training"),
    (r"t2m-?gpt|humanml3d|amass", "T2M-GPT / HumanML3D are trained on AMASS, which forbids commercial model training"),
    (r"kimodo(?!.*soma)", "Kimodo-SMPLX-RP is under NVIDIA's research licence"),
    (r"gaea", "Gaea Community edition is non-commercial"),
    (r"tripo|meshy", "Tripo / Meshy free-tier outputs are non-commercial or CC BY"),
)


class BlockedModelError(RuntimeError):
    """The model's licence does not allow its output in a commercial game."""


def require_commercial(model: str) -> None:
    """Raise BlockedModelError if `model` (a name or Hugging Face id) may not be used."""
    name = model.lower().replace("_", "-").replace(" ", "-")
    for pattern, reason in BLOCKED_MODELS:
        if re.search(pattern, name):
            raise BlockedModelError(f"model '{model}' has a licence warning: {reason}. See tools/lib/licences.py")
