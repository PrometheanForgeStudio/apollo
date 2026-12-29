"""Reading parameters, and what a run of a built-in pipeline is given."""

from __future__ import annotations

from tools.core import quality
from tools.core.pipeline import ParamSpec

SOURCES = {
    # source choice -> (stage capability, default provider, artifact name of the mesh, input wiring)
    "procedural": ("mesh.generate.procedural", "blender-procedural"),
    "kiln": ("mesh.compile.from-text", "kiln3d"),
    "image": ("mesh.generate.from-image", "pixal3d"),
    "import": ("source.import", "file-import"),
    "addon": ("mesh.generate.addon", "addon"),
}

# Parameters that order one change to one version, never inherited by the next.
ONE_OFF = (
    "fix_version",
    "spots",
    "skin_version",
    "skin",
    "skin_seed",
    "graft_version",
    "neck_cut",
    "parts_version",
    "parts",
)

# The pipelines that reduce a mesh to the budget, and so take it from the detail tier.
REDUCES = ("prop-3d", "prop-3d-from-brief", "prop-sheet-3d", "character-3d")

# Set beside a budget that came from the tier, so that a new version asks the tier again.
FROM_TIER = "budget_from_tier"


def run_params(pipeline_id: str, carried: dict, given: dict, asset: dict, same_build: bool = False) -> dict:
    """A run's parameters: an earlier version's `carried` over, what was `given` now, and the
    triangle budget of the asset's detail tier where nobody typed one."""
    # A spot fix, a skin or a moved joint keeps the mesh, so it keeps the budget it was built to.
    # `same_build` runs part of an earlier version again, so its one-off orders stay.
    params = {k: v for k, v in carried.items() if same_build or k not in ONE_OFF}
    reused = any(
        {**params, **given}.get(k) if same_build else given.get(k)
        for k in ("fix_version", "skin_version", "joint_version")
    )
    if not reused and params.pop(FROM_TIER, None):
        params.pop("max_triangles", None)
    params.update(given)
    if given.get("max_triangles"):
        params.pop(FROM_TIER, None)
    budget = quality.tier_budget(asset)
    if budget and pipeline_id in REDUCES and not reused and not params.get("max_triangles"):
        params.update({"max_triangles": str(budget), FROM_TIER: asset["tier"]})
    return params


def positive_number(p: dict, name: str, default: float | None, whole: bool = False) -> float | None:
    """A parameter that has to be a number above zero, or empty for the default."""
    value = p.get(name)
    if value is None or value == "":
        return default
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number, not {value!r}") from None
    if not 0 < number < float("inf") or (whole and not number.is_integer()):
        raise ValueError(f"{name} must be a {'whole number' if whole else 'number'} above zero")
    return int(number) if whole else number


def lod_count(p: dict) -> int:
    """How many lighter copies to make: 0 (none, the default) to 3."""
    value = p.get("lods")
    if value is None or str(value) in ("", "0"):
        return 0
    if str(value) not in ("1", "2", "3"):
        raise ValueError(f"lods must be 0 to 3, not {value!r}")
    return int(value)


def texture_format(p: dict) -> str:
    """`keep` leaves each texture as it came; `webp` re-encodes them all, much smaller."""
    value = p.get("texture_format") or "keep"
    if value not in ("keep", "webp"):
        raise ValueError(f"texture_format must be keep or webp, not {value!r}")
    return value


def cleanup(p: dict) -> str:
    """How a mesh over its budget is brought down: see process_mesh.py."""
    value = p.get("cleanup") or "auto"
    if value not in ("auto", "rebuild", "quads", "decimate"):
        raise ValueError(f"cleanup must be auto, rebuild, quads or decimate, not {value!r}")
    return value


def is_yes(p: dict, name: str, default: str) -> bool:
    value = p.get(name) or default
    if value not in ("yes", "no", True, False):
        raise ValueError(f"{name} must be yes or no, not {value!r}")
    return value in ("yes", True)


def lod_params(p: dict, levels: int) -> dict:
    return {
        "levels": levels,
        "bake": is_yes(p, "lod_bake", "yes"),
        "max_texture_px": positive_number(p, "max_texture_px", 2048, whole=True),
    }


def upright(p: dict, generated: bool) -> bool:
    """`auto` stands up what a model generated; a file the user made keeps its own angle."""
    choice = p.get("upright")
    if choice is None or choice == "" or choice == "auto":
        return generated
    if choice in (True, "yes"):
        return True
    if choice in (False, "no"):
        return False
    raise ValueError(f"upright must be auto, yes or no, not {choice!r}")


def required(p: dict, name: str, what: str) -> str:
    value = str(p.get(name) or "").strip()
    if not value:
        raise ValueError(f"choose {what} ({name})")
    return value


def ranged(p: dict, name: str, default: int | None, low: int, high: int) -> int | None:
    n = positive_number(p, name, default, whole=True)
    if n is not None and not low <= n <= high:
        raise ValueError(f"{name} must be between {low} and {high}, not {n}")
    return n


ENGINE = ParamSpec("engine", "Engine", "choice", "godot", ["godot", "unreal", "unity", "generic"])
