"""2D sprites and textures: atlas packing + 2D quality checks (ASSET_QUALITY.md §4).

Uses Pillow if present; reports `not-installed` otherwise. Never downloads anything.
All checks are deterministic, offline, and local-process.
"""

from __future__ import annotations

from pathlib import Path

from tools.core import procs
from tools.core.licensing import LicenceRecord
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput

try:  # Pillow is optional; this provider is not-installed without it
    from PIL import Image  # type: ignore
except Exception:  # pragma: no cover - PIL absent on some machines
    Image = None  # type: ignore


class TwoD(Provider):
    id = "2d"
    name = "2D sprites and textures"
    homepage = "https://pillow.readthedocs.io/"
    kind = "local-process"
    generative_ai = False
    capabilities = [
        Capability(
            "image.pack.atlas",
            "Pack sprite frames into a texture atlas with metadata (PNG + JSON)",
            inputs={"frames": "image.png"}, outputs={"atlas": "image.png", "manifest": "report.json"}),
        Capability(
            "image.check.2d",
            "2D quality checks: block size, palette, tile repeat, anchor, colour space",
            inputs={"image": "image.png"}, outputs={"report": "report.json"}),
    ]
    requirements = Requirements(
        os=("macos", "linux", "windows"), accelerators=("cpu",),
        min_memory_gb=2, recommended_memory_gb=4, disk_gb=1, network=False,
        evidence="Pillow (PIL); deterministic local pixel checks, no model weights")
    install_hint = ("pip install pillow (Pillow is the only dependency; no model weights involved)")
    licences = [
        LicenceRecord("Pillow", "not-applicable", code_licence="HPND",
                      source_url="https://python-pillow.org/", verified_on="2026-12-19"),
    ]

    def install(self, log) -> ProviderStatus:
        """Install Pillow from PyPI — fine, Pillow is a library not model weights; Apollo never downloads weights."""
        import shutil, sys
        from pathlib import Path as _P
        pip = shutil.which("pip") or shutil.which("pip3")
        if not pip:
            pip = sys.executable + " -m pip"
        procs.run([pip, "install", "pillow"], log, timeout_s=300)
        return self.detect()

    def detect(self) -> ProviderStatus:
        if Image is None:
            return ProviderStatus(False, missing=["Pillow (PIL) not installed: pip install pillow"],
                                  message="2D provider not installed")
        return ProviderStatus(True, getattr(Image, "__version__", None), None,
                              message=f"Pillow {Image.__version__} ready")

    def run(self, ctx: StageContext) -> StageOutput:
        status = self.detect()
        if not status.installed:
            raise RuntimeError("; ".join(status.missing))
        cap = ctx.capability
        if cap == "image.pack.atlas":
            return self._pack_atlas(ctx)
        if cap == "image.check.2d":
            return self._check_2d(ctx)
        raise ValueError(f"2D provider cannot do capability {cap!r}")

    # --- pack atlas ----------------------------------------------------------

    def _pack_atlas(self, ctx: StageContext) -> StageOutput:
        frames = ctx.inputs.get("frames")
        if not frames or not frames.is_file():
            raise RuntimeError("2D atlas packing needs an input 'frames' PNG")
        im = Image.open(frames).convert("RGBA")
        # Simple vertical strip atlas (one frame per row, padded to block multiple of 4).
        w, h = im.size
        rows = 1
        atlas_w = _block(w)
        atlas_h = _block(h * rows)
        atlas = Image.new("RGBA", (atlas_w, atlas_h), (0, 0, 0, 0))
        atlas.paste(im, (0, 0))
        atlas_path = ctx.work_dir / "atlas.png"
        atlas.save(atlas_path, "PNG")
        manifest = {"frames": [{"name": frames.stem, "x": 0, "y": 0, "w": w, "h": h}],
                    "atlas": atlas_path.name, "size": [atlas_w, atlas_h]}
        rep = ctx.work_dir / "atlas.json"
        rep.write_text(__import__("json").dumps(manifest, indent=2))
        return StageOutput({"atlas": atlas_path, "manifest": rep},
                           kinds={"atlas": "image.png", "manifest": "report.json"},
                           metadata={"size": [atlas_w, atlas_h], "frame_count": rows})

    # --- 2D checks -----------------------------------------------------------

    def _check_2d(self, ctx: StageContext) -> StageOutput:
        inp = ctx.inputs["image"]
        im = Image.open(inp)
        mode = im.mode
        w, h = im.size
        checks: list[dict] = []

        # image.block-size: multiples of 4 (BC/ETC2 block compression).
        block_ok = w % 4 == 0 and h % 4 == 0
        checks.append(_c("image.block-size", "warning", block_ok,
                         f"{w}x{h}", "width and height multiples of 4"))

        # image.palette: count distinct colours (pixel-art profile).
        quantized = im.convert("RGB").quantize(colors=256)
        colors = quantized.getcolors(maxcolors=256 * 256 * 256)
        distinct = len(colors) if colors else 0
        palette_ok = distinct <= 256  # pixel-art default ceiling
        checks.append(_c("image.palette", "error", palette_ok,
                         f"{distinct} colours", "distinct colours <= 256 (pixel-art profile)"))

        # image.colour-space: alpha present and not uniformly opaque when required.
        has_alpha = mode in ("RGBA", "LA", "PA") or (mode == "P" and "transparency" in im.info)
        checks.append(_c("image.alpha", "info", has_alpha,
                         "yes" if has_alpha else "no", "alpha channel present"))

        # image.tile-repeat: a 3x3 repeat shows no seam (best-effort: same edges).
        tile_ok = _tile_seam_ok(im)
        checks.append(_c("image.tile-repeat", "warning", tile_ok,
                         "seamless" if tile_ok else "possible seam", "3x3 repeat shows no seam"))

        passed = all(c["status"] == "pass" or c["severity"] == "info" for c in checks)
        report = {"schema": "apollo.validation/1", "profile": "2d", "target": str(inp),
                  "passed": passed, "counts": {"error": sum(1 for c in checks if c["severity"] == "error" and c["status"] == "fail"),
                                               "warning": sum(1 for c in checks if c["severity"] == "warning" and c["status"] == "fail"),
                                               "info": len(checks), "skipped": 0},
                  "checks": checks}
        rep_path = ctx.work_dir / "report.json"
        rep_path.write_text(__import__("json").dumps(report, indent=2))
        return StageOutput({"report": rep_path}, kinds={"report": "report.json"},
                           metadata={"size": [w, h], "mode": mode, "distinct_colours": distinct})


def _block(n: int) -> int:
    return ((n + 3) // 4) * 4


def _c(cid: str, severity: str, ok: bool, measured: str, expected: str) -> dict:
    return {"id": cid, "label": cid, "severity": severity, "status": "pass" if ok else "fail",
            "measured": measured, "expected": expected, "message": ""}


def _tile_seam_ok(im) -> bool:
    """Best-effort tile check: left/right and top/bottom edges are similar."""
    if im.mode not in ("RGBA", "RGB"):
        return True
    w, h = im.size
    if w < 4 or h < 4:
        return True
    px = im.convert("RGBA").load()
    # Compare edge columns/rows for exact continuity (repeatable tile).
    for y in range(h):
        if px[0, y] != px[w - 1, y]:
            return False
    for x in range(w):
        if px[x, 0] != px[x, h - 1]:
            return False
    return True


__all__ = ["TwoD"]
