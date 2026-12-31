"""Set up the Pixal3D engine for Apollo: build raven38/pixal3d.cpp and fetch its weights.

    python -m tools.core.pixal3d_setup                 # says what it needs, then asks
    python -m tools.core.pixal3d_setup --yes           # agreed beforehand
    python -m tools.core.pixal3d_setup --from DIR      # reuse a checkout and weights you already have

Stdlib only. The source commit and the weight revision are pinned, and every weight file is
checked against its SHA-256. The step-count patch is adapted from AssetFurnace
(Bingeljell/image-to-3dlab, Apache-2.0, commit 019edc4, scripts/patch_pixal3d_steps.py);
see THIRD_PARTY_NOTICES.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

if __package__:
    from muse.models.pixal3d import shape_patch as pixal3d_shape_patch
else:
    import pixal3d_shape_patch

UPSTREAM = "https://github.com/raven38/pixal3d.cpp.git"
COMMIT = "c89126d7c8daabcd7635c73bc826e33107bcd038"
WEIGHTS_REPO = "raven38/pixal3d-sv-q8_0-v1"
WEIGHTS_REVISION = "46d399ac986f45a0d7f5b1ca5058614d8729a131"
MANIFEST = "pixal3d-models.json"
MANIFEST_SHA256 = "e127c0f70e6dc43c07b4c1afc896a7e14353e5c2e7aa6ce0fd82406a6a94c61e"
MV_REPO = "raven38/pixal3d-q8_0-v1"                 # front + back
MV_REVISION = "1c4f4bdddb5fef1dc5efa512d4b88e899b10bd91"
MV_MANIFEST_SHA256 = "5648ee78259808ff2b664574a666cd880c2c2b584ab8cd225bf80480e17d669f"
MV_DOWNLOAD_GB = 8.1
MATTE_REPO = "ilintar/trellis2-gguf"
MATTE_REVISION = "a57397bd3d351599d9729fc144b3f87c3f87d65b"
MATTE = "birefnet.gguf"
MATTE_SHA256 = "10c5dd4dcac904cf81c9a16180eb66f167dd52ab55867f54a44567b0b2babbc1"
# TRELLIS.2 (8-bit), from the same repository and revision as the matting model. Five of these
# files are the ones Pixal3D already has, so only the five flow models are new.
TRELLIS_DOWNLOAD_GB = 6.9
TRELLIS_FILES = {
    "ss_flow.gguf": "ea6d8a42b20661a5c6a52e5ffbdc1df7aca9b212792193873b418c69f871422c",
    "shape_flow_512.gguf": "29b639f4ff22ded8f91b619376a835f64b9874b0ebcadb9ac6c305195bf5d1f9",
    "shape_flow_1024.gguf": "997e9fc10ab95fda11c4cd1cbaf425101980ac36a2ef80e9c83e0b9c4bfc9680",
    "tex_flow_512.gguf": "389a2cbdda59d53b21e5989650d9d36b7ac603266eaef06712cd07a9fc377210",
    "tex_flow_1024.gguf": "cb2cb3aee74ba09c018f918ed8c146bc7e4f96335b61fa0d1fc1ff1a7811e6da",
    "dinov3.gguf": "0dd4ffd4b46a248f5b7d49c35275d68461fbf73f57ddb4c1fa8afb4f7bb45a0d",
    "ss_dec.gguf": "2790b5eecb261cc877d9bf175ce2bd6dd48cd65be8c042c5f5bc023dfca01cf7",
    "shape_dec.gguf": "0de7c7a675022dd8696d526a9279e5a50b2a35c8a79452f434a72dc53d40f169",
    "tex_dec.gguf": "88b4fced46455e02f316664d5c43584a311921dd9a1cdc1b7b7d981cca9214d4",
    MATTE: MATTE_SHA256,
}
LICENCE_FILES = ("DINOV3_LICENSE.md", "LICENSE.md", "MIT_LICENSE.md", "README.md")
DOWNLOAD_GB = 9.3

STEPS_MARKER = "i2l_steps"
_SIGNATURE = "std::vector<float> sample_flow(const FlowFwdProj& fwd, std::vector<float> sample,\n"
_PARAMS = ("                               const SamplerParams& sp,\n"
           "                               std::vector<std::vector<float>>* trace) {\n"
           "    const float sm = sp.sigma_min;\n")
_PARAMS_PATCHED = (
    "                               const SamplerParams& sp_in,\n"
    "                               std::vector<std::vector<float>>* trace) {\n"
    "    // i2l_steps: PIXAL3D_STEPS=N overrides the stage's hard-coded step count.\n"
    "    SamplerParams sp = sp_in;\n"
    "    sp.steps = i2l_steps_override(sp_in.steps, std::getenv(\"PIXAL3D_STEPS\"));\n"
    "    if (sp.steps != sp_in.steps)\n"
    "        printf(\"      [flow] PIXAL3D_STEPS=%d overrides %d steps\\n\", sp.steps, sp_in.steps);\n"
    "    const float sm = sp.sigma_min;\n")
_HELPER = (
    "// i2l_steps: parse PIXAL3D_STEPS. Anything but a whole number 1..50 keeps the default.\n"
    "static int i2l_steps_override(int fallback, const char* raw) {\n"
    "    if (!raw || !*raw) return fallback;\n"
    "    char* end = nullptr;\n"
    "    const long v = std::strtol(raw, &end, 10);\n"
    "    if (*end != '\\0' || v < 1 || v > 50) return fallback;\n"
    "    return (int)v;\n"
    "}\n\n")


def engine_dir() -> Path:
    override = os.environ.get("APOLLO_PIXAL3D_DIR")
    return Path(override).expanduser() if override else Path.home() / "apollo" / "engines" / "pixal3d.cpp"


def models_dir() -> Path:
    return engine_dir() / "models" / "pixal3d-sv"


def mv_models_dir() -> Path:
    return engine_dir() / "models" / "pixal3d-q8_0-v1"


def trellis_models_dir() -> Path:
    return engine_dir() / "models" / "trellis2-q8"


def cli_path() -> Path:
    name = "trellis-cli.exe" if sys.platform.startswith("win") else "trellis-cli"
    build = engine_dir() / "build"
    release = build / "Release" / name      # Visual Studio generators put it here
    return release if release.exists() else build / name


def steps_patched() -> bool:
    source = engine_dir() / "src" / "flow_runner.cpp"
    return source.is_file() and STEPS_MARKER in source.read_text(encoding="utf-8")


def shape_supported() -> bool:
    """Whether the built engine can save a model's shape and repaint it (skins). Read from the binary."""
    cli = cli_path()
    return cli.is_file() and pixal3d_shape_patch.LOAD_ENV.encode() in cli.read_bytes()


def patch_steps(source: str) -> str:
    """The step-count override applied to flow_runner.cpp. Idempotent."""
    if STEPS_MARKER in source:
        return source
    if _SIGNATURE not in source or _PARAMS not in source:
        raise RuntimeError("flow_runner.cpp no longer matches the step patch; check the pinned commit")
    source = source.replace(_SIGNATURE, _HELPER + _SIGNATURE, 1)
    return source.replace(_PARAMS, _PARAMS_PATCHED, 1)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def fetch(url: str, target: Path, expected: str | None = None) -> None:
    """Download `url` to `target`; a file that fails its checksum is never kept."""
    if target.is_file() and (expected is None or sha256(target) == expected):
        return
    print(f"downloading {target.name}", flush=True)
    part = target.with_name(target.name + ".part")
    with urllib.request.urlopen(url, timeout=120) as response, part.open("wb") as out:
        total = int(getattr(response, "headers", {}).get("Content-Length") or 0) // 1_000_000
        done, shown = 0, 0
        while block := response.read(1 << 20):
            out.write(block)
            done += len(block)
            if total and done // 1_000_000 - shown >= max(total // 50, 50):
                shown = done // 1_000_000
                print(f"  {target.name} {shown}/{total} MB", flush=True)
    if expected is not None and sha256(part) != expected:
        part.unlink()
        raise RuntimeError(f"{target.name}: checksum mismatch, download discarded")
    part.replace(target)


def _link(source: Path, target: Path) -> None:
    """A hard link (no extra disk), or a copy where the filesystem cannot."""
    if target.exists():
        return
    try:
        os.link(source.resolve(), target)
    except OSError:
        shutil.copy2(source, target)


def _run(*argv: str | Path) -> None:
    subprocess.run([str(a) for a in argv], check=True)


def get_source(existing: Path | None) -> None:
    root = engine_dir()
    if not (root / "CMakeLists.txt").is_file():
        root.parent.mkdir(parents=True, exist_ok=True)
        if existing:
            shutil.copytree(existing, root, symlinks=True, dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("build", "models"))
        else:
            _run("git", "clone", "--no-checkout", UPSTREAM, root)
    # Back to the pinned commit without local edits, then apply Apollo's patches.
    _run("git", "-C", root, "checkout", "--force", COMMIT)
    if not (root / "thirdparty" / "ggml" / "CMakeLists.txt").is_file():
        _run("git", "-C", root, "submodule", "update", "--init", "--recursive")
    flow = root / "src" / "flow_runner.cpp"
    flow.write_text(patch_steps(flow.read_text(encoding="utf-8")), encoding="utf-8")
    main_cpp = root / "src" / "trellis_cli.cpp"
    main_cpp.write_text(pixal3d_shape_patch.apply(main_cpp.read_text(encoding="utf-8")), encoding="utf-8")


def get_weights(existing: Path | None) -> None:
    target = models_dir()
    target.mkdir(parents=True, exist_ok=True)
    have = existing / "models" / "pixal3d-sv" if existing else None
    if have and have.is_dir():
        for source in have.iterdir():
            if source.is_file():
                _link(source, target / source.name)
    base = f"https://huggingface.co/{WEIGHTS_REPO}/resolve/{WEIGHTS_REVISION}"
    fetch(f"{base}/{MANIFEST}", target / MANIFEST, MANIFEST_SHA256)
    for entry in json.loads((target / MANIFEST).read_text(encoding="utf-8"))["files"]:
        name = Path(entry["name"]).name
        fetch(f"{base}/{name}", target / name, entry["sha256"])
    fetch(f"https://huggingface.co/{MATTE_REPO}/resolve/{MATTE_REVISION}/{MATTE}", target / MATTE, MATTE_SHA256)
    for name in LICENCE_FILES:
        fetch(f"{base}/{name}", target / name)


def get_multiview_weights(existing: Path | None) -> None:
    """The front + back set. Files shared with the single-view set are linked, not fetched again."""
    target = mv_models_dir()
    target.mkdir(parents=True, exist_ok=True)
    for folder in ([existing / "models" / target.name] if existing else []):
        if folder.is_dir():
            for source in folder.iterdir():
                if source.is_file():
                    _link(source, target / source.name)
    base = f"https://huggingface.co/{MV_REPO}/resolve/{MV_REVISION}"
    fetch(f"{base}/{MANIFEST}", target / MANIFEST, MV_MANIFEST_SHA256)
    for entry in json.loads((target / MANIFEST).read_text(encoding="utf-8"))["files"]:
        name = Path(entry["name"]).name
        shared = models_dir() / name
        if not (target / name).is_file() and shared.is_file() and sha256(shared) == entry["sha256"]:
            _link(shared, target / name)
        fetch(f"{base}/{name}", target / name, entry["sha256"])
    for name in LICENCE_FILES:
        fetch(f"{base}/{name}", target / name)


def get_trellis_weights(existing: Path | None) -> None:
    """TRELLIS.2: files Pixal3D already has are linked, the rest fetched and checked."""
    target = trellis_models_dir()
    target.mkdir(parents=True, exist_ok=True)
    have = [models_dir(), *([existing / "models" / target.name] if existing else [])]
    base = f"https://huggingface.co/{MATTE_REPO}/resolve/{MATTE_REVISION}"
    for name, digest in TRELLIS_FILES.items():
        for folder in have:
            source = folder / name
            if not (target / name).is_file() and source.is_file() and sha256(source) == digest:
                _link(source, target / name)
        fetch(f"{base}/{name}" if name == MATTE else f"{base}/q8/{name}", target / name, digest)
    if (models_dir() / "DINOV3_LICENSE.md").is_file():
        _link(models_dir() / "DINOV3_LICENSE.md", target / "DINOV3_LICENSE.md")


def cmake_flags() -> list[str]:
    """Metal is picked up by default on a Mac; Linux and Windows name their GPU toolkit."""
    flags = ["-DCMAKE_BUILD_TYPE=Release"]
    if sys.platform != "darwin":
        if shutil.which("nvcc"):
            flags += ["-DGGML_CUDA=ON", "-DCMAKE_CUDA_ARCHITECTURES=native"]
        elif shutil.which("hipcc"):
            flags += ["-DGGML_HIP=ON"]
        else:
            raise RuntimeError("no nvcc or hipcc on PATH: install the CUDA toolkit or ROCm's HIP SDK")
    return flags + os.environ.get("PIXAL3D_CMAKE_FLAGS", "").split()


def build() -> None:
    root = engine_dir()
    generator = ["-G", "Ninja"] if shutil.which("ninja") else []
    _run("cmake", "-S", root, "-B", root / "build", *generator, *cmake_flags())
    _run("cmake", "--build", root / "build", "--config", "Release", "--target", "trellis-cli",
         "-j", str(max(1, (os.cpu_count() or 2) - 1)))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--yes", action="store_true", help="you have agreed to the download and licences")
    parser.add_argument("--from", dest="existing", type=Path, help="an existing pixal3d.cpp folder to reuse")
    parser.add_argument("--multiview", action="store_true",
                        help="also fetch the front + back weights (up to 8.1 GB more)")
    parser.add_argument("--trellis", action="store_true",
                        help=f"also fetch TRELLIS.2 ({TRELLIS_DOWNLOAD_GB} GB more)")
    args = parser.parse_args(argv)
    existing = args.existing.expanduser().resolve() if args.existing else None
    if existing and not (existing / "CMakeLists.txt").is_file():
        parser.error(f"{existing} is not a pixal3d.cpp checkout")
    missing = [tool for tool in ("git", "cmake") if not shutil.which(tool)]
    if missing:
        print(f"install {' and '.join(missing)} first", file=sys.stderr)
        return 1
    print(f"Pixal3D engine -> {engine_dir()}\n"
          f"  source:  {UPSTREAM} at {COMMIT[:7]} (MIT), built on this machine\n"
          f"  weights: {'reused from ' + str(existing) if existing else f'{DOWNLOAD_GB} GB from Hugging Face'}\n"
          f"  front + back: {f'up to {MV_DOWNLOAD_GB} GB more' if args.multiview else 'no (--multiview)'}\n"
          f"  TRELLIS.2: {f'{TRELLIS_DOWNLOAD_GB} GB more' if args.trellis else 'no (--trellis)'}\n"
          "  licences: Pixal3D code and flow weights MIT; image encoder DINOv3 License; matting model MIT")
    if not args.yes and input("Continue? [y/N] ").strip().lower() != "y":
        return 1
    try:
        get_source(existing)
        get_weights(existing)
        if args.multiview:
            get_multiview_weights(existing)
        if args.trellis:
            get_trellis_weights(existing)
        build()
    except (OSError, RuntimeError, subprocess.CalledProcessError) as e:
        print(f"setup failed: {e}", file=sys.stderr)
        return 1
    print(f"ready: {cli_path()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
