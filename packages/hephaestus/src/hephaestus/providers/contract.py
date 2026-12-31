"""What a provider is and what passes between it and the pipeline engine."""

from __future__ import annotations

import abc
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

from hephaestus.hardware import Hardware
from hephaestus.licensing import LicenceRecord
from hephaestus.progress import Step
from hephaestus.providers.assessment import assess


# How a provider is reached.
KINDS = ("local-process", "python-worker", "blender", "engine", "http", "comfyui", "mcp", "remote")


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
    order: int = 1000        # lower comes first among the providers of one capability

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
