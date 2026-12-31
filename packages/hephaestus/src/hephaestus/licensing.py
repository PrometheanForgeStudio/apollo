"""Licence records: code, weights and output terms kept apart, and never assumed clear.

A provider declares one LicenceRecord per component it uses (the tool, each model's weights).
An artifact's rights are the *worst* classification of every component that touched it, and of
every artifact it was derived from. Unknown stays unknown: nothing is labelled commercially clear
without a record that says so, with a source and a date.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Iterable

from hephaestus.lib.licences import BLOCKED_MODELS, BlockedModelError, require_commercial

# Ordered from best to worst: the worst one wins when components are combined.
CLASSIFICATIONS = (
    "not-applicable",        # a deterministic tool whose output belongs to the user (e.g. Blender, Godot)
    "commercial-clear",      # commercial use allowed, worldwide, without conditions we know of
    "conditional",           # commercial use allowed with conditions (attribution, revenue cap, AUP...)
    "unknown",               # nobody has checked: treat as not cleared
    "non-commercial",        # may not be used for a commercial game
    "territory-restricted",  # excludes a territory the project needs (e.g. the EU)
)

BLOCKING = {"non-commercial", "territory-restricted"}


@dataclass
class LicenceRecord:
    component: str                 # e.g. "Pixal3D weights (raven38/pixal3d-sv-q8_0-v1)"
    classification: str            # one of CLASSIFICATIONS
    code_licence: str | None = None
    weights_licence: str | None = None
    output_terms: str | None = None
    source_url: str | None = None
    verified_on: str | None = None  # ISO date the source was read; None = not verified
    conditions: list[str] = field(default_factory=list)
    notes: str | None = None

    def __post_init__(self) -> None:
        if self.classification not in CLASSIFICATIONS:
            raise ValueError(f"unknown licence classification {self.classification!r}")
        if self.classification == "commercial-clear" and not (self.source_url and self.verified_on):
            raise ValueError(f"{self.component}: 'commercial-clear' needs a source_url and verified_on date")

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "LicenceRecord":
        return cls(**{k: d.get(k) for k in cls.__dataclass_fields__ if k in d})


def worst(classes: Iterable[str]) -> str:
    """The most restrictive classification; an empty input is 'unknown' (no evidence)."""
    ranked = [c for c in classes if c in CLASSIFICATIONS]
    if not ranked:
        return "unknown"
    return max(ranked, key=CLASSIFICATIONS.index)


def combine(records: Iterable[LicenceRecord]) -> dict:
    """A summary for an artifact: overall classification, all conditions, every component."""
    records = list(records)
    meaningful = [r for r in records if r.classification != "not-applicable"]
    overall = worst(r.classification for r in meaningful) if meaningful else (
        "not-applicable" if records else "unknown")
    conditions = sorted({c for r in records for c in r.conditions})
    return {
        "classification": overall,
        "blocked": overall in BLOCKING,
        "conditions": conditions,
        "components": [r.to_dict() for r in records],
    }


def check_model_name(name: str) -> str | None:
    """The reason a model name is on the deny-list (tools/lib/licences.py), or None."""
    try:
        require_commercial(name)
    except BlockedModelError as e:
        return str(e)
    return None


__all__ = ["LicenceRecord", "CLASSIFICATIONS", "BLOCKING", "worst", "combine", "check_model_name", "BLOCKED_MODELS"]
