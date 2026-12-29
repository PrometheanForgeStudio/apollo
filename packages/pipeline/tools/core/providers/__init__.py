"""The provider contract and registry. See docs/INTEGRATION_CONTRACT.md.

A provider is anything that can do a capability: a generator (Pixal3D), a
processor (Blender), a checker (Godot's importer), a remote service. The core never names one;
pipelines ask the registry for a capability and the user (or the pipeline's default) picks.
"""

from __future__ import annotations

import abc
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

from tools.core.progress import Step
from tools.core.hardware import Hardware
from tools.core.licensing import LicenceRecord

# How a provider is reached.
KINDS = ("local-process", "python-worker", "blender", "engine", "http", "comfyui", "mcp", "remote")

# What the registry tells the user about running a provider here.
SUITABLE = "suitable"                # installed and the machine meets its requirements
REDUCED = "reduced"                  # runs, but below the recommended memory: slower or lower settings
NOT_INSTALLED = "not-installed"      # would run here; needs installing first
OTHER_MACHINE = "other-machine"      # needs an OS or accelerator this machine does not have
EXTERNAL = "external"                # a remote service: needs opt-in, may cost money, receives your data
UNSUPPORTED = "unsupported"          # cannot be used (e.g. blocked licence)


@dataclass
class Requirements:
    os: tuple[str, ...] = ("macos", "windows", "linux")
    accelerators: tuple[str, ...] = ("cpu",)     # any one of these is enough
    min_memory_gb: float | None = None           # system RAM below this: will not run
    recommended_memory_gb: float | None = None   # below this: REDUCED
    min_gpu_memory_gb: float | None = None       # VRAM, or the usable share of unified memory
    disk_gb: float | None = None                 # downloads + install, when known
    network: bool = False                        # needs the internet at run time
    uploads_user_data: bool = False              # sends prompts/images/files to a third party
    cost: str = "free"                           # "free", or a short statement of what it costs
    evidence: str | None = None                  # where these numbers come from


@dataclass
class Capability:
    id: str                    # e.g. "mesh.generate.from-image"
    summary: str
    inputs: dict[str, str] = field(default_factory=dict)    # name -> artifact kind or param type
    outputs: dict[str, str] = field(default_factory=dict)   # name -> artifact kind


@dataclass
class ProviderStatus:
    installed: bool
    version: str | None = None
    location: str | None = None
    missing: list[str] = field(default_factory=list)   # what is absent (binary, weights, venv...)
    message: str = ""


@dataclass
class Assessment:
    level: str
    reasons: list[str]


@dataclass
class StageContext:
    """What a provider gets when the pipeline engine asks it to do one stage."""
    stage_id: str
    capability: str
    work_dir: Path                       # empty folder the provider writes into
    inputs: dict[str, Path]              # named input artifacts from earlier stages
    params: dict[str, Any]
    log: Path                            # append tool output here
    cancelled: Callable[[], bool]
    timeout_s: float | None = None


@dataclass
class StageOutput:
    """What a provider returns: files it made, and facts about how."""
    artifacts: dict[str, Path]           # name -> file inside work_dir
    kinds: dict[str, str] = field(default_factory=dict)  # name -> artifact kind
    metadata: dict[str, Any] = field(default_factory=dict)
    model: str | None = None             # model identifier, when a model was used
    seed: int | None = None
    licences: list[LicenceRecord] = field(default_factory=list)  # beyond the provider's own


class Provider(abc.ABC):
    id: str
    name: str
    kind: str
    homepage: str
    capabilities: list[Capability]
    requirements: Requirements
    licences: list[LicenceRecord]
    remote: bool = False     # True: never used unless the user opts in for this run
    generative_ai: bool = False  # True: the provider's model-generated output counts as AI-generated for Steam disclosure
    installable: bool = False  # True: install() really installs it; otherwise the user follows install_hint
    install_hint: str = ""   # how the user (or Apollo) installs it, e.g. "pipx install pagan-gen"

    @abc.abstractmethod
    def detect(self) -> ProviderStatus:
        """Is it installed here, which version, and what is missing. Must be quick and side-effect free."""

    @abc.abstractmethod
    def run(self, ctx: StageContext) -> StageOutput:
        """Do one stage. Raise an exception with a readable message on failure."""

    def install(self, log: Path | None = None) -> ProviderStatus:
        """Install this provider (e.g. pipx/pip). Returns the post-install status; raises on failure.

        `log` (when given) receives progress output. The default implementation just reports what
        is missing; subclasses that can be installed from Apollo override this to actually download
        and install. Apollo never downloads model weights — the user installs them externally per
        `install_hint`.
        """
        status = self.detect()
        if status.installed:
            return status
        hint = self.install_hint or "see the provider's homepage"
        raise NotImplementedError(f"{self.id} cannot be installed from Apollo: {hint}")

    def progress(self, log: str) -> Step | None:
        """How far the running stage is, from its log. None when the tool does not say."""
        return None

    def capability(self, cap_id: str) -> Capability | None:
        return next((c for c in self.capabilities if c.id == cap_id), None)

    def is_generative_ai(self) -> bool:
        """True when this provider is a generative-AI model (counts toward Steam disclosure)."""
        return bool(self.generative_ai)

    def describe(self, hw: Hardware | None = None, status: ProviderStatus | None = None) -> dict:
        status = status or self.detect()
        out = {
            "id": self.id, "name": self.name, "kind": self.kind, "homepage": self.homepage, "remote": self.remote,
            "generative_ai": self.generative_ai,
            "capabilities": [asdict(c) for c in self.capabilities],
            "requirements": asdict(self.requirements),
            "licences": [lic.to_dict() for lic in self.licences],
            "status": asdict(status),
            "installable": self.installable, "install_hint": self.install_hint,
        }
        if hw is not None:
            out["assessment"] = asdict(assess(self, hw, status))
        return out


def approval_needed(provider: Provider):
    """The licence warning a person has to approve before this provider runs, or None."""
    from tools.core import optin
    from tools.core.licensing import BLOCKING

    wanted = getattr(provider, "opt_in", None)
    if wanted:
        return optin.OPT_INS[wanted]
    limited = [lic for lic in provider.licences if lic.classification in BLOCKING]
    if not limited:
        return None
    what = "; ".join(f"{lic.component} is {lic.classification}" for lic in limited)
    return optin.OptIn(provider.id, provider.name, (),
                       f"WARNING: {what}. What it makes may not be allowed in a game you sell, or where you "
                       "are. Read the licence; approving means you take that on yourself.",
                       next((lic.source_url for lic in limited if lic.source_url), ""))


def assess(provider: Provider, hw: Hardware, status: ProviderStatus) -> Assessment:
    """Can this provider run here? Conservative: memory below the minimum is a no."""
    from tools.core import optin

    req = provider.requirements
    needed = approval_needed(provider)
    if needed and not optin.accepted(needed.id):
        return Assessment(UNSUPPORTED, ["off until you approve its licence warning (Models & tools)"])
    if provider.remote:
        why = ["remote service: runs only when you opt in for a run"]
        if req.uploads_user_data:
            why.append("your prompts/files are sent to the provider")
        if req.cost != "free":
            why.append(f"cost: {req.cost}")
        return Assessment(EXTERNAL, why)
    reasons: list[str] = []
    if hw.os not in req.os:
        reasons.append(f"needs {' or '.join(req.os)}; this is {hw.os}")
    if not set(req.accelerators) & hw.accelerator_kinds:
        reasons.append(f"needs one of {', '.join(req.accelerators)}; found {', '.join(sorted(hw.accelerator_kinds))}")
    if req.min_memory_gb and hw.memory_gb is not None and hw.memory_gb < req.min_memory_gb:
        reasons.append(f"needs {req.min_memory_gb:g} GB memory; this machine has {hw.memory_gb:g} GB")
    gpu = hw.best_gpu_memory_gb()
    if req.min_gpu_memory_gb and "cpu" not in req.accelerators and (gpu is None or gpu < req.min_gpu_memory_gb):
        reasons.append(f"needs {req.min_gpu_memory_gb:g} GB GPU memory; usable here: {gpu or 'unknown'}")
    if reasons:
        return Assessment(OTHER_MACHINE, reasons)
    if not status.installed:
        return Assessment(NOT_INSTALLED, status.missing or [status.message or "not found"])
    if req.recommended_memory_gb and hw.memory_gb is not None and hw.memory_gb < req.recommended_memory_gb:
        return Assessment(REDUCED, [f"{req.recommended_memory_gb:g} GB recommended; this machine has {hw.memory_gb:g} GB. "
                                    "Close other heavy apps; expect it to be slow"])
    return Assessment(SUITABLE, [status.message] if status.message else [])


class Registry:
    def __init__(self) -> None:
        self._providers: dict[str, Provider] = {}

    def register(self, provider: Provider) -> None:
        if provider.kind not in KINDS:
            raise ValueError(f"{provider.id}: unknown kind {provider.kind}")
        if provider.id in self._providers:
            raise ValueError(f"provider {provider.id} registered twice")
        self._providers[provider.id] = provider

    # Ids that saved plans may still name, and what replaced them.
    RENAMED = {"assetfurnace-pixal3d": "pixal3d"}

    def get(self, provider_id: str) -> Provider:
        provider_id = self.RENAMED.get(provider_id, provider_id)
        try:
            return self._providers[provider_id]
        except KeyError:
            raise KeyError(f"no provider {provider_id!r}; known: {', '.join(sorted(self._providers))}") from None

    def all(self) -> list[Provider]:
        return list(self._providers.values())

    def for_capability(self, cap_id: str) -> list[Provider]:
        return [p for p in self._providers.values() if p.capability(cap_id)]


def default_registry() -> Registry:
    """Every built-in provider. Third-party providers: see docs/PLUGIN_SDK.md."""
    from tools.core.providers.addon import AddOn
    from tools.core.providers.hero import HeadCrop, HeadGraft
    from tools.core.providers.parts import DrawPart, PlaceParts
    from tools.core.providers.pixelize import Pixelize
    from tools.core.providers.sprite import SpriteProcess
    from tools.core.providers.hunyuan import Hunyuan3D
    from tools.core.providers.qwen_image import QwenImage, QwenViews
    from tools.core.providers.sf3d import StableFast3D
    from tools.core.providers.pixal3d import Pixal3D
    from tools.core.providers.blender import (BlenderLods, BlenderProcessor, BlenderProps, BlenderProcedural,
                                              BlenderBuild, BlenderRepaint, BlenderScript,
                                              BlenderThumbnail)
    from tools.core.providers.comfyui import ComfyUI
    from tools.core.providers.gltfpack import Gltfpack
    from tools.core.providers.godot import GodotImport
    from tools.core.providers.importer import FileImport
    from tools.core.providers.inspect import GltfInspector
    from tools.core.providers.kiln_rig import KilnGaits, KilnMotions, SkinTokensRig, UniMate
    from tools.core.providers.meshy import Meshy
    from tools.core.providers.spot_fix import SpotFix
    from tools.core.providers.pixel_match import PixelMatch
    from tools.core.providers.textart import Kiln3D, Pagan, Segan
    from tools.core.providers.trellis import Trellis
    from tools.core.providers.huggingface import HfFlux, HfTrellis
    from tools.core.providers.twod import TwoD
    from tools.core.providers.mflux import MfluxFlux2
    from tools.core.providers.back_view import BackView
    from tools.core.providers.birefnet import BirefNet
    from tools.core.providers.rigify import BlenderRigify
    from tools.core.providers.ace_step import AceStep
    from tools.core.providers.ffmpeg_audio import FfmpegAudio
    from tools.core.providers.sfx_synth import ProceduralSfx
    from tools.core.providers.moss_sfx import MossSoundEffect
    from tools.core.providers.node_worker import NodeWorker
    from tools.core.providers.unreal import UnrealImport
    from tools.core.providers.unity import UnityImport
    from tools.core.plugins import load_plugins

    reg = Registry()
    providers = [FileImport(), BlenderProcedural(), Pixal3D(), Hunyuan3D(), StableFast3D(), QwenImage(), QwenViews(), AddOn(), BlenderThumbnail(), BlenderProcessor(),
                 GltfInspector(), GodotImport(), Kiln3D(), Pagan(), Segan(), MfluxFlux2(), BirefNet(),
                 BlenderRigify(), Trellis(), TwoD(), AceStep(), FfmpegAudio(), ProceduralSfx(), MossSoundEffect(),
                 HfFlux(), HfTrellis(),
                 UnrealImport(), UnityImport(), ComfyUI(), BlenderLods(), BlenderProps(), SkinTokensRig(), KilnMotions(), KilnGaits(), UniMate(), HeadCrop(), HeadGraft(), SpriteProcess(), Pixelize(), DrawPart(), PlaceParts(), PixelMatch(), BackView(), SpotFix(), BlenderRepaint(), Gltfpack(), Meshy(), BlenderScript(),
                 BlenderBuild(), NodeWorker()]
    for p in providers:
        reg.register(p)
    load_plugins(reg)
    return reg
