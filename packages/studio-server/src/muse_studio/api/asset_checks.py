"""Checking a version, and the request bodies of the asset work that follows."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from muse_studio import assets
from muse_studio.api.common import Active, Category, Runs, StudioRoute
from muse_studio.host import host

router = APIRouter(route_class=StudioRoute)


class CheckIn(BaseModel):
    kind: Literal["views", "uv", "print", "fidelity", "motion", "gltf"]
    process: Literal["fdm", "resin"] = "fdm"
    azimuth: float = Field(default=0, ge=-180, le=180)
    elevation: float = Field(default=0, ge=-90, le=90)
    height_mm: float | None = Field(default=None, gt=0, le=5000)
    parts: int | None = Field(default=None, ge=1, le=100)
    brim_mm: float | None = Field(default=None, ge=0, le=20)
    supports: bool = False
    against_version: str | None = Field(default=None, pattern=r"^v\d{4,}$")
    slice: bool = False
    assembly: list[str] = Field(default=[], max_length=20, description="asset-id/v0001")


class DetailsIn(BaseModel):
    name: str | None = Field(default=None, max_length=200)
    category: str | None = None
    brief: str | None = Field(default=None, max_length=4000)
    tags: list[str] | None = Field(default=None, max_length=30)
    kind: str | None = None
    target: str | None = None
    tier: str | None = None
    style: str | None = Field(default=None, max_length=400)


class DefaultsIn(BaseModel):
    target: str | None = None
    tier: str | None = None
    style: str | None = Field(default=None, max_length=400)


class VariationIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    change: str = Field(default="", max_length=4000)


class VariationsIn(BaseModel):
    version: str
    variations: list[VariationIn] = Field(min_length=1, max_length=12)
    copy_notes: bool = True


class BatchItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    category: Category = host().categories[0]
    brief: str = Field(default="", max_length=4000)
    method: Literal["scripted", "marketplace", "ai", "geometry-nodes"] = "scripted"


class BatchIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    items: list[BatchItemIn] = Field(min_length=1, max_length=50)
    target: str | None = None
    tier: str | None = None
    style: str | None = Field(default=None, max_length=400)
    palette: str | None = Field(default=None, max_length=2000)
    engine: str = host().targets[0]


class CouponIn(BaseModel):
    shape: Literal["diamond", "round"] = "diamond"
    peg_mm: float | None = Field(default=None, ge=1, le=20)
    depth_mm: float | None = Field(default=None, ge=1, le=20)
    clear_mm: list[float] = Field(default=[], max_length=8)
    chamfer_mm: float | None = Field(default=None, ge=0, le=3)


class ConvertIn(BaseModel):
    format: Literal[
        "glb",
        "fbx",
        "usdz",
        "stl",
        "stl-parts",
        "3mf",
        "stl-flat",
        "coupon",
        "lods",
        "web",
        "meshopt",
        "ktx2",
        "blend",
        "bundle",
    ]
    formats: list[str] = Field(default=[], max_length=14, description="For bundle")
    coupon: CouponIn | None = None
    max_texture: int | None = Field(
        default=None, ge=64, le=8192, description="For web: no texture larger than this, in pixels"
    )


class ProjectionIn(BaseModel):
    azimuth: float = Field(default=0, ge=-180, le=180)
    elevation: float = Field(default=0, ge=-90, le=90)


class ReferenceIn(BaseModel):
    path: str = Field(min_length=1, max_length=4000)


class ModelImportIn(BaseModel):
    path: str = Field(min_length=1, max_length=1000)
    name: str = Field(min_length=1, max_length=200)
    category: Category = host().categories[0]


class CopyIn(BaseModel):
    version: str
    name: str = Field(min_length=1, max_length=200)


class FinishesIn(BaseModel):
    version: str
    finishes: list[dict[str, Any]] = Field(min_length=1, max_length=16)


@router.post("/assets/{asset_id}/versions/{version}/check")
def run_check(asset_id: str, version: str, body: CheckIn, project: Active) -> dict:
    """Render or measure a version. The version itself is not touched."""
    options = {
        "height_mm": body.height_mm,
        "parts": body.parts,
        "brim_mm": body.brim_mm,
        "supports": body.supports,
        "against_version": body.against_version,
        "slice": body.slice,
        "assembly": body.assembly,
    }
    out = assets.check_version(
        project, asset_id, version, body.kind, body.process, body.azimuth, body.elevation, options
    )
    root = (project.library / asset_id / "reviews" / version).resolve()
    out["images"] = [Path(p).resolve().relative_to(root).as_posix() for p in out["images"]]
    return out


@router.post("/assets/{asset_id}/versions/{version}/projection")
def put_picture_on_model(
    asset_id: str, version: str, body: ProjectionIn, project: Active, runs: Runs
) -> dict:
    """The reference picture's detail on the model, as a new version."""
    return assets.project_photo(runs, project, asset_id, version, body.azimuth, body.elevation)


@router.get("/assets/{asset_id}/versions/{version}/made")
def version_made(asset_id: str, version: str, project: Active) -> dict:
    """The files already converted from a version, and its last check reports."""
    return assets.made(project, asset_id, version)
