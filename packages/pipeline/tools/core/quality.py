"""Checks against what the asset is for: detail tier, usual object heights, and what a web page can
carry. All are advice, never a gate. The numbers are blender-kiln's (MIT, studio/checks.py)."""

from __future__ import annotations

import re

TARGETS = ("web", "mobile", "desktop", "print")
TIERS = ("lightweight", "balanced", "detailed")
KINDS = ("hero", "prop", "background")
RANGES = {
    "lightweight": {"hero": (3000, 8000), "prop": (300, 1500), "background": (50, 300)},
    "balanced": {"hero": (8000, 20000), "prop": (1500, 5000), "background": (300, 1500)},
    "detailed": {"hero": (20000, 80000), "prop": (5000, 15000), "background": (1500, 5000)},
}
USUAL_HEIGHT = {"character": 1.75, "chair": 0.85, "table": 0.75, "door": 2.10}
WEB_TEXTURE_PX = 1024
# For a phone: a starting point chosen by the owner. Nothing here was measured on a device.
MOBILE_TRIANGLES = 5000
MOBILE_TEXTURE_PX = 1024


def kind_of(asset: dict) -> str:
    """hero, prop or background: what was said, else what the category implies."""
    if asset.get("kind") in KINDS:
        return asset["kind"]
    return {"character": "hero", "environment": "background"}.get(asset.get("category"), "prop")


def tier_budget(asset: dict) -> int | None:
    """The top of the triangle range for the asset's detail tier, or None when it says no tier."""
    tier = asset.get("tier")
    if tier not in RANGES or asset.get("target") == "print":   # a slicer takes the mesh as it is
        return None
    return RANGES[tier][kind_of(asset)][1]


def advise(report, model, asset: dict) -> None:
    """Add to a validation report what only the asset's target and tier can say. `model` is the
    parsed GLB; `asset` holds name, category, kind, target and tier, any of them missing."""
    target, tier = asset.get("target"), asset.get("tier")
    if tier in RANGES and target != "print":      # a slicer takes the mesh as it is
        low, high = RANGES[tier][kind_of(asset)]
        count = model.triangles
        report.add("mesh.tier", f"Triangles for a {tier} {kind_of(asset)}",
                   "warning" if count > 2 * high else "info", "fail" if count > high else "pass",
                   measured=count, expected=f"{low} to {high}",
                   message="below the range" if count < low else "")
    words = set(re.findall(r"[a-z]+", f"{asset.get('name', '')} {asset.get('category', '')}".lower()))
    known = next((k for k in USUAL_HEIGHT if k in words), None)
    if known and model.size:
        height, usual = model.size[1], USUAL_HEIGHT[known]
        report.add("scale.usual", f"Usual height of a {known}", "warning",
                   "pass" if abs(height / usual - 1) <= 0.35 else "fail",
                   measured=round(height, 3), expected=f"about {usual} m")
    advise_target(report, model, target)


def _over(model, limit: int) -> list[str]:
    return [f"{i.name or i.index}: {i.width}x{i.height}" for i in model.images
            if i.width and i.height and max(i.width, i.height) > limit]


def advise_target(report, model, target: str | None) -> None:
    """The checks of what the asset has to run on."""
    if target == "mobile":
        report.add("mobile.triangles", f"Triangles <= {MOBILE_TRIANGLES} for mobile", "warning",
                   "fail" if model.triangles > MOBILE_TRIANGLES else "pass",
                   measured=model.triangles, expected=f"<= {MOBILE_TRIANGLES}")
        big = _over(model, MOBILE_TEXTURE_PX)
        report.add("mobile.textures", f"Textures <= {MOBILE_TEXTURE_PX}px for mobile", "warning",
                   "fail" if big else "pass", measured=len(model.images), message="; ".join(big[:5]))
    if target == "web":
        big = _over(model, WEB_TEXTURE_PX)
        report.add("texture.web", f"Textures <= {WEB_TEXTURE_PX}px for the web", "warning",
                   "fail" if big else "pass", measured=len(model.images), message="; ".join(big[:5]))
        meshes = {"KHR_draco_mesh_compression", "EXT_meshopt_compression"} & set(model.extensions_used)
        heavy = [i for i in model.images if i.mime not in ("image/webp", "image/ktx2")]
        report.add("web.compression", "Compressed for the web", "info", "fail" if not meshes or heavy else "pass",
                   measured=", ".join(sorted(meshes)) or "meshes not compressed",
                   message="make a web copy before shipping it" if not meshes or heavy else "")
