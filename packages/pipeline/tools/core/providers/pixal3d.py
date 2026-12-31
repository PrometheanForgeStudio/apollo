"""Pixal3D: one picture of an object -> textured GLB, through the pixal3d.cpp C++/GGML engine.

Runs `trellis-cli` directly. Set the engine up with `python -m tools.core.pixal3d_setup`;
this provider never downloads anything. The tuned guidance value, the default step count and
the turn to face +Z are adapted from AssetFurnace (Apache-2.0, commit 019edc4,
scripts/pixal3d_generate.py); see THIRD_PARTY_NOTICES.md.
"""

from __future__ import annotations

import json
import os
import shutil
import struct
import sys
from pathlib import Path

from tools.core import pixal3d_setup as setup
from tools.core import procs
from tools.core.licensing import LicenceRecord
from tools.core.progress import engine_step
from tools.core.providers import Capability, Provider, ProviderStatus, Requirements, StageContext, StageOutput
from tools.lib.ai_defaults import mlx_venv_python

VIEWS_SCRIPT = Path(__file__).resolve().parents[1] / "ai_scripts" / "views.py"

# The 20 degree camera the single-view weights are designed around, in radians.
FOV = "0.3490658503988659"
# Structure guidance. The engine's default of 7.5 can drop thin parts; 10 keeps them.
GUIDANCE = "10.0"
# Steps per flow on a patched build; the engine's own count is 12.
FAST_STEPS = 8

SETUP_HINT = ("python -m tools.core.pixal3d_setup (in packages/pipeline): builds the engine and fetches "
              "9.3 GB of weights after asking")

MATTE_LICENCE = LicenceRecord("BiRefNet weights (GGUF, engine background removal)", "commercial-clear",
                              weights_licence="MIT", source_url="https://huggingface.co/ZhengPeng7/BiRefNet",
                              verified_on="2026-12-18")


def has_alpha(image: Path) -> bool:
    """True when a PNG carries an alpha channel or a transparency chunk."""
    data = image.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return False
    return data[25] in (4, 6) or b"tRNS" in data[:data.find(b"IDAT")]


def face_front(glb: Path) -> None:
    """The engine writes models facing -Z; glTF's front is +Z. Turn the scene half way about Y."""
    data = glb.read_bytes()
    magic, version, _ = struct.unpack_from("<4sII", data, 0)
    length, kind = struct.unpack_from("<I4s", data, 12)
    if magic != b"glTF" or kind != b"JSON":
        raise RuntimeError("the engine did not write a GLB")
    gltf = json.loads(data[20:20 + length])
    nodes = gltf.setdefault("nodes", [])
    for scene in gltf.get("scenes", []):
        nodes.append({"name": "front", "rotation": [0, 1, 0, 0], "children": scene.get("nodes", [])})
        scene["nodes"] = [len(nodes) - 1]
    body = json.dumps(gltf, separators=(",", ":")).encode()
    body += b" " * (-len(body) % 4)
    rest = data[20 + length:]
    header = struct.pack("<4sIII4s", b"glTF", version, 20 + len(body) + len(rest), len(body), b"JSON")
    glb.write_bytes(header + body + rest)


class Pixal3D(Provider):
    order = 30
    id = "pixal3d"
    progress = staticmethod(engine_step)
    name = "Pixal3D"
    kind = "local-process"
    homepage = "https://github.com/raven38/pixal3d.cpp"
    generative_ai = True
    install_hint = SETUP_HINT
    capabilities = [Capability("mesh.generate.from-image",
                               "Textured GLB from one picture of the object (Pixal3D single-view, C++/GGML)",
                               inputs={"image": "image.png", "seed": "int"}, outputs={"mesh": "mesh.glb"}),
                    Capability("mesh.generate.from-views",
                               "Textured GLB from front and back pictures, and optionally the sides (Pixal3D multi-view)",
                               inputs={"image": "image.png", "back": "image.png", "seed": "int"},
                               outputs={"mesh": "mesh.glb"}),
                    Capability("mesh.repaint.shape", "Paint a saved Pixal3D shape from new pictures (skins)",
                               inputs={"image": "image.png", "shape": "shape.bin", "shape_info": "report.json"},
                               outputs={"mesh": "mesh.glb"})]
    requirements = Requirements(
        os=("macos", "linux", "windows"), accelerators=("metal", "cuda", "rocm"),
        min_memory_gb=16, recommended_memory_gb=32, disk_gb=10,
        evidence="AssetFurnace README (32 GB Macs recommended). Run here through AssetFurnace's script: 511 s on "
                 "M1 Pro 16 GB. Windows and Linux builds are not verified")
    licences = [
        LicenceRecord("pixal3d.cpp code", "not-applicable", code_licence="MIT",
                      source_url="https://github.com/raven38/pixal3d.cpp", verified_on="2026-12-25"),
        # Which weight set ran (single- or multi-view) is the artifact's `model`.
        LicenceRecord("Pixal3D flow weights (raven38 pixal3d-sv-q8_0-v1 or, from several views, pixal3d-q8_0-v1)",
                      "commercial-clear", weights_licence="MIT",
                      source_url="https://huggingface.co/raven38", verified_on="2026-12-25"),
        LicenceRecord("DINOv3 encoder (bundled)", "conditional", weights_licence="DINOv3 License",
                      conditions=["Show 'Built with DINOv3' and include the DINOv3 licence"],
                      source_url="https://ai.meta.com/resources/models-and-libraries/dinov3-license/",
                      verified_on="2026-12-18"),
    ]

    def detect(self) -> ProviderStatus:
        root = setup.engine_dir()
        missing = []
        if not setup.cli_path().is_file():
            missing.append(f"engine not built ({setup.cli_path()}); run {SETUP_HINT}")
        if not (setup.models_dir() / setup.MANIFEST).is_file():
            missing.append(f"weights not found in {setup.models_dir()}")
        return ProviderStatus(not missing, setup.COMMIT[:7], str(root), missing,
                              message="" if missing else "Pixal3D ready")

    def _check_framing(self, ctx: StageContext) -> None:
        """A new picture whose cut-out moved would slide all the paint: stop before the slow part."""
        for old, new in (("original", "image"), ("original_back", "back")):
            if old in ctx.inputs and new in ctx.inputs:
                procs.run([mlx_venv_python(), VIEWS_SCRIPT, "framing", Path(ctx.inputs[old]).resolve(),
                           Path(ctx.inputs[new]).resolve()], ctx.log, cwd=ctx.work_dir,
                          timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)

    def run(self, ctx: StageContext) -> StageOutput:
        status = self.detect()
        if not status.installed:
            raise RuntimeError("; ".join(status.missing))
        image = Path(ctx.inputs["image"]).resolve()
        out = (ctx.work_dir / "pixal3d.glb").resolve()
        seed = int(ctx.params.get("seed") if ctx.params.get("seed") is not None else 42)
        repaint = ctx.capability == "mesh.repaint.shape"
        both = "back" in ctx.inputs
        if repaint:
            if not setup.shape_supported():
                raise RuntimeError("this engine build cannot repaint a saved shape; run the setup again")
            self._check_framing(ctx)
        models = setup.mv_models_dir() if both else setup.models_dir()
        if both and not (models / setup.MANIFEST).is_file():
            raise RuntimeError("front + back weights are not installed: run " + SETUP_HINT.split(":")[0]
                               + " --multiview")
        steps = int(ctx.params.get("steps") or (FAST_STEPS if setup.steps_patched() else 12))
        if steps != 12 and not setup.steps_patched():
            raise RuntimeError("this engine build cannot change the step count; run the setup again")

        if both:
            matte = False
            engine_views, paint_views = ctx.work_dir / "views", ctx.work_dir / "paint-views"
            procs.run([mlx_venv_python(), VIEWS_SCRIPT, "rig", image, Path(ctx.inputs["back"]).resolve(),
                       engine_views.resolve(), paint_views.resolve(),
                       *(Path(ctx.inputs[side]).resolve() for side in ("right", "left") if side in ctx.inputs)],
                      ctx.log, cwd=ctx.work_dir,
                      timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
            argv: list = [setup.cli_path(), "--views", engine_views.resolve(), "--models", models.resolve(),
                          "--seed", str(seed), "--res", "1024", "--pixal3d-weights", "mv", "--gss", GUIDANCE, out]
        else:
            matte = not has_alpha(image)    # an RGBA picture is taken as already cut out
            argv = [setup.cli_path(), "--sv-image", image]
            if matte:
                argv += ["--bg-removal", "birefnet"]
            argv += ["--fov", FOV, "--models", models.resolve(), "--seed", str(seed), "--res", "1024",
                     "--pixal3d-weights", "sv", "--gss", GUIDANCE, out]
        env = os.environ.copy()
        env["PIXAL3D_STEPS"] = str(steps)
        # The shape is kept beside every model, so it can take new skins later.
        shape = (ctx.work_dir / "shape.bin").resolve()
        for name in ("PIXAL3D_SAVE_SHAPE", "PIXAL3D_LOAD_SHAPE"):
            env.pop(name, None)
        if repaint:
            shutil.copy2(ctx.inputs["shape"], shape)
            env["PIXAL3D_LOAD_SHAPE"] = str(shape)
        elif setup.shape_supported():
            env["PIXAL3D_SAVE_SHAPE"] = str(shape)
        if sys.platform == "linux":
            env["LD_LIBRARY_PATH"] = os.pathsep.join(
                filter(None, [str(setup.cli_path().parent), env.get("LD_LIBRARY_PATH")]))
        # The engine finds its GPU kernels relative to its own folder.
        procs.run(argv, ctx.log, cwd=setup.engine_dir(), env=env, timeout_s=ctx.timeout_s, cancelled=ctx.cancelled)
        if not out.exists():
            raise RuntimeError("Pixal3D finished but wrote no GLB; see the log")
        # For Pixel Match: the model as the engine wrote it, with the camera it was made with.
        extra, extra_kinds = {}, {}
        if both:
            cameras = paint_views / "transforms.json"
            pictures = {"picture": paint_views / "view_000.png", "picture_back": paint_views / "view_180.png"}
        else:
            cameras = out.with_suffix(".svviews") / "transforms.json"
            pictures = {"picture": out.with_suffix(".svviews") / "input.png"}
        if cameras.is_file() and all(p.is_file() for p in pictures.values()):
            raw = ctx.work_dir / "unturned.glb"
            shutil.copy2(out, raw)
            extra = {"raw": raw, "cameras": cameras, **pictures}
            extra_kinds = {"raw": "mesh.unturned", "cameras": "cameras.json",
                           **{name: "image.png" for name in pictures}}
        face_front(out)
        if shape.is_file():
            # What a skin needs: the shape, how it was made, and the pictures that made it.
            info = ctx.work_dir / "shape.json"
            info.write_text(json.dumps({"seed": seed, "steps": steps, "views": 1 if not both else
                                        2 + 2 * ("right" in ctx.inputs)}), encoding="utf-8")
            extra.update(shape=shape, shape_info=info)
            extra_kinds.update(shape="shape.bin", shape_info="report.json")
            for name, given in (("input", "image"), ("input_back", "back")):
                if given in ctx.inputs:
                    extra[name] = ctx.work_dir / f"{name}.png"
                    shutil.copy2(ctx.inputs[given], extra[name])
                    extra_kinds[name] = "image.png"
        return StageOutput(
            {"mesh": out, **extra}, kinds={"mesh": "mesh.glb", **extra_kinds}, model="pixal3d-q8_0-v1" if both else "pixal3d-sv-q8_0-v1", seed=seed,
            metadata={"engine_commit": setup.COMMIT, "weights_revision": setup.MV_REVISION if both else setup.WEIGHTS_REVISION,
                      "steps": steps, "guidance": float(GUIDANCE), "resolution": 1024,
                      "input_sha256": setup.sha256(image), "engine_matting": matte},
            licences=[MATTE_LICENCE] if matte else [])


PROVIDERS = (Pixal3D,)
