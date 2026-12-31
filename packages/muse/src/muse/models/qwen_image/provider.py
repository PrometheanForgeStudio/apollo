"""Qwen-Image 2.1 on stable-diffusion.cpp: the second picture model, off until its licence is approved.

Settings (8 steps, guidance 1.0, euler, sizes in multiples of 32) adapted from image-to-3dlab's
viewer/image_api.py (Apache-2.0, commit 019edc4).
"""

from __future__ import annotations

from muse.models.flux import klein, install as sdcpp_setup
from hephaestus import optin
from hephaestus.licensing import LicenceRecord
from hephaestus.providers import ProviderStatus, Requirements
from muse.models.flux.back_view_provider import BackView
from muse.models.flux.provider import MfluxFlux2

_LICENCES = [
    LicenceRecord("stable-diffusion.cpp", "not-applicable", code_licence="MIT",
                  source_url="https://github.com/leejet/stable-diffusion.cpp", verified_on="2026-12-26"),
    LicenceRecord("Qwen-Image 2.1 weights", "non-commercial", weights_licence="Qwen Research License",
                  source_url=optin.QWEN_IMAGE.licence_url, conditions=["Built with Qwen"],
                  notes="Who owns the pictures was not verified by Apollo"),
]
_REQUIREMENTS = Requirements(
    os=("macos", "linux", "windows"), accelerators=("metal", "cuda", "rocm"),
    min_memory_gb=24, recommended_memory_gb=32, disk_gb=15, network=False,
    evidence="14.2 GB of weights; not run by Apollo",
)


def _detect() -> ProviderStatus:
    if klein.engine(model="qwen") is None:
        return ProviderStatus(False, missing=["install Qwen-Image from Models & tools"])
    exe = str(sdcpp_setup.binary())
    return ProviderStatus(True, sdcpp_setup.TAG, exe, message=f"Qwen-Image ready ({exe})")


class QwenImage(MfluxFlux2):
    order = 90
    id = "qwen-image"
    name = "Qwen-Image 2.1"
    homepage = "https://huggingface.co/Qwen/Qwen-Image-2.1"
    opt_in = optin.QWEN_IMAGE.id
    model, model_name, default_steps, default_size = "qwen", "Qwen-Image-2.1", 8, 768
    requirements = _REQUIREMENTS
    licences = _LICENCES
    install_hint = "Approve its licence, then install it from Models & tools"

    def detect(self) -> ProviderStatus:
        return _detect()


class QwenViews(BackView):
    order = 100
    id = "qwen-views"
    name = "Qwen-Image views"
    opt_in = optin.QWEN_IMAGE.id
    model, model_name, default_steps = "qwen", "Qwen-Image-2.1", 8
    requirements = _REQUIREMENTS
    licences = _LICENCES
    install_hint = QwenImage.install_hint

    def detect(self) -> ProviderStatus:
        return _detect()


PROVIDERS = (QwenImage, QwenViews)
