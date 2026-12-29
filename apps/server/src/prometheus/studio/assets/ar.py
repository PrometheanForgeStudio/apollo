"""A version on a phone, in AR."""

import json
from pathlib import Path

from prometheus.studio import phone, qr
from prometheus.studio.assets.library import show
from prometheus.studio.assets.processing import convert
from prometheus.studio.pipeline import PipelineError
from prometheus.studio.projects import Project

PHONE_FINISHES = 8
"""Each finish is a Blender run for its iPhone file; a phone's screen holds no more anyway."""


def phone_link(project: Project, asset_id: str, version: str) -> dict:
    """A QR code to this version in AR, served on the local network for a while. A model with
    finishes offers them on the page."""
    glb = Path(convert(project, asset_id, version, "glb")["path"])

    def files(plain: Path, finish: str | None = None) -> dict:
        found = {"glb": plain}
        try:
            usdz = convert(project, asset_id, version, "usdz", finish=finish)
            found["usdz"] = Path(usdz["path"])
        except PipelineError:
            pass  # Android still works without it
        return found

    default = files(glb)
    try:  # Android's viewer loads the compressed copy much sooner
        web = Path(convert(project, asset_id, version, "web")["path"])
        if web.stat().st_size < glb.stat().st_size:
            default["glb"] = web
    except PipelineError:
        pass
    finishes = []
    for name in _finish_names(glb)[:PHONE_FINISHES]:
        try:
            one = Path(convert(project, asset_id, version, "glb", finish=name)["path"])
        except PipelineError:
            continue
        finishes.append({"name": name, "files": files(one, name)})
    out = phone.SHARE.link(show(project, asset_id)["name"], default, finishes)
    return out | {"qr": qr.svg(out["url"]), "finishes": [f["name"] for f in finishes]}


def _finish_names(glb: Path) -> list[str]:
    """The finishes a GLB offers (KHR_materials_variants), from its JSON chunk."""
    with glb.open("rb") as f:
        head = f.read(20)
        if len(head) < 20 or head[:4] != b"glTF":
            return []
        doc = json.loads(f.read(int.from_bytes(head[12:16], "little")))
    variants = doc.get("extensions", {}).get("KHR_materials_variants", {}).get("variants", [])
    return [v["name"] for v in variants if v.get("name")]
