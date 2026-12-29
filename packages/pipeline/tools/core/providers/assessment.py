"""Can a provider run on this machine, and has its licence warning been approved."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from tools.core.hardware import Hardware

if TYPE_CHECKING:
    from tools.core.providers.contract import Provider, ProviderStatus


# What the registry tells the user about running a provider here.
SUITABLE = "suitable"                # installed and the machine meets its requirements
REDUCED = "reduced"                  # runs, but below the recommended memory: slower or lower settings
NOT_INSTALLED = "not-installed"      # would run here; needs installing first
OTHER_MACHINE = "other-machine"      # needs an OS or accelerator this machine does not have
EXTERNAL = "external"                # a remote service: needs opt-in, may cost money, receives your data
UNSUPPORTED = "unsupported"          # cannot be used (e.g. blocked licence)


@dataclass
class Assessment:
    level: str
    reasons: list[str]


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
