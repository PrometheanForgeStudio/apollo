"""Every model, tool and dependency Apollo can use: whether it is here, what it costs, and how to
get or remove it. Behind the studio's Downloads tab and `python -m tools component`.

Nothing here runs by itself. An install names its size, source and licence first, downloads only
after consent, and uses pinned revisions. Only what Apollo itself downloaded can be removed:
caches shared with other programs, the AI Python environment and programs installed on the system
are left alone. System programs are installed by the machine's own package manager.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from tools.core import acestep_setup as acestep
from tools.core import claude_acp_setup as claude_acp
from tools.core import gltf_validator_setup as gltf_validator
from tools.core import gltfpack_setup as gltfpack
from tools.core import hunyuan_setup as hunyuan
from tools.core import locate, moss_setup as moss, optin, segment, system_packages
from tools.core import pixal3d_setup as pixal
from tools.core import realesrgan_setup as esrgan
from tools.core import sdcpp_setup as sdcpp
from tools.core import sf3d_setup as sf3d
from tools.core import usd_check_setup as usd_check
from tools.core.providers import pixelize
from tools.core.providers.kiln_rig import KILN, unimate_home
from tools.core.storage import FileLock
from tools.lib.ai_defaults import acestep_dir, ai_env_dir, autorig_py, hf_hub_cache, mlx_venv_python

HEADROOM_GB = 2      # free space kept beyond a download
UNIMATE_GB = 3.2
FLUX = ("black-forest-labs/FLUX.2-klein-4B", "e7b7dc27f91deacad38e78976d1f2b499d76a294",
        ["tokenizer/*", "transformer/*", "text_encoder/*", "vae/*"])
BIREFNET = ("ZhengPeng7/BiRefNet", "ee8863f3d5a45cee9a24359528309b5b8b8ced06", None)
SAM2 = (segment.REPO, segment.REVISION, segment.FILES)
XPIXEL = (pixelize.REPO, pixelize.REVISION, [pixelize.LORA, "README.md"])
HUB = {"flux2-klein": FLUX, "birefnet": BIREFNET, "sam2": SAM2, "xpixel": XPIXEL}   # Hugging Face downloads
# import name -> pip name, for the AI environment the picture tools run in.
PYTHON = {"numpy": "numpy", "PIL": "pillow", "scipy": "scipy", "cv2": "opencv-python-headless",
          "torch": "torch", "transformers": "transformers", "timm": "timm", "kornia": "kornia",
          "mflux": "mflux", "huggingface_hub": "huggingface_hub", "trimesh": "trimesh", "rtree": "rtree"}
if sys.platform != "darwin":
    del PYTHON["mflux"]                # runs on Apple's MLX only
AI_PYTHON_VERSION = "3.12"             # for a new environment; an existing one is kept as it is
TOOLS = {
    # id: (name, what for, its download page, licence)
    "blender": ("Blender", "processes, rigs and renders every model", "https://www.blender.org/download/",
                "GPL"),
    "godot": ("Godot", "checks that a model imports in the game engine", "https://godotengine.org/download/",
              "MIT"),
    "ffmpeg": ("FFmpeg", "converts and measures audio", "https://ffmpeg.org/download.html", "LGPL or GPL"),
    "git": ("Git", "fetches the engine's source", "https://git-scm.com/downloads", "GPL-2.0"),
    "node": ("Node.js", "runs web games, the glTF Validator and Claude Code in the chat",
             "https://nodejs.org/en/download", "MIT"),
    "cmake": ("CMake", "builds the engine", "https://cmake.org/download/", "BSD-3-Clause"),
    "uv": ("uv", "creates the AI Python environment and installs its packages",
           "https://docs.astral.sh/uv/getting-started/installation/", "Apache-2.0 or MIT"),
}


@dataclass
class Component:
    id: str
    name: str
    kind: str                          # "model" | "tool" | "python"
    purpose: str
    licence: str = ""
    source: str = ""
    size_gb: float | None = None       # what an install downloads
    installed: bool = False
    location: str = ""
    used_gb: float | None = None       # on disk now; files linked into two sets count in both
    needs: list[str] = field(default_factory=list)      # components to install first
    missing: str = ""
    installable: bool = False
    removable: bool = False
    hint: str = ""                     # what to do by hand when Apollo cannot
    terms: str = ""                    # to agree to before it can be installed or used
    agreed: str = ""                   # the country declared when agreeing
    command: str = ""                  # what an install runs, when that changes the system


def _used(folder: Path) -> float | None:
    if not folder.is_dir():
        return None
    return round(sum(p.stat().st_size for p in folder.rglob("*") if p.is_file()) / 1e9, 2)


def _manifest_complete(folder: Path) -> bool:
    try:
        files = json.loads((folder / pixal.MANIFEST).read_text(encoding="utf-8"))["files"]
    except (OSError, ValueError, KeyError):
        return False
    return all((folder / Path(f["name"]).name).is_file() for f in files)


def _engine_models() -> list[Component]:
    sets = [
        ("pixal3d", "Pixal3D", "image-to-3D from one picture; also builds the engine", pixal.models_dir(),
         pixal.DOWNLOAD_GB, "Weights MIT; DINOv3 encoder: DINOv3 License; matting MIT",
         f"https://huggingface.co/{pixal.WEIGHTS_REPO}", []),
        ("pixal3d-multiview", "Pixal3D front and back", "builds from two or four pictures", pixal.mv_models_dir(),
         pixal.MV_DOWNLOAD_GB, "MIT; DINOv3 License", f"https://huggingface.co/{pixal.MV_REPO}", ["pixal3d"]),
        ("trellis2", "TRELLIS.2", "a second image-to-3D model", pixal.trellis_models_dir(),
         pixal.TRELLIS_DOWNLOAD_GB, "MIT; DINOv3 License", f"https://huggingface.co/{pixal.MATTE_REPO}", ["pixal3d"]),
    ]
    out = []
    for cid, name, purpose, folder, size, licence, source, needs in sets:
        complete = (all((folder / n).is_file() for n in pixal.TRELLIS_FILES) if cid == "trellis2"
                    else _manifest_complete(folder))
        built = pixal.cli_path().is_file()
        out.append(Component(cid, name, "model", purpose, licence, source, size, complete and built, str(folder),
                             _used(folder), needs, "" if complete and built else
                             ("the engine is not built" if complete else "weights not downloaded"),
                             installable=True, removable=folder.is_dir()))
    return out


def _snapshot(repo: str, revision: str) -> Path:
    return hf_hub_cache() / ("models--" + repo.replace("/", "--")) / "snapshots" / revision


def _hub_models() -> list[Component]:
    out = []
    for cid, name, purpose, (repo, revision, _), size, licence, probe, needs in (
            ("flux2-klein", "FLUX.2 klein 4B", "draws concept, back and skin pictures", FLUX, 15.0, "Apache-2.0",
             "transformer/diffusion_pytorch_model.safetensors", []),
            ("birefnet", "BiRefNet", "removes picture backgrounds", BIREFNET, 0.9, "MIT", "model.safetensors", []),
            ("sam2", "SAM 2.1 large", "finds where each animation part sits on a 2D picture", SAM2, 0.9, "Apache-2.0",
             "model.safetensors", []),
            ("xpixel", "XPixel (pixel-art LoRA)", "redraws a picture as true pixel art", XPIXEL, 0.1,
             "CC-BY-SA-4.0 (credit required, share alike)", pixelize.LORA, ["flux2-klein"])):
        folder = _snapshot(repo, revision)
        here = (folder / probe).is_file()
        out.append(Component(cid, name, "model", purpose, licence, f"https://huggingface.co/{repo}", size, here,
                             str(folder), None, ["python-packages", *needs], "" if here else "weights not downloaded",
                             installable=True,
                             hint="Kept in the Hugging Face cache, which other programs share: remove it there."))
    return out


def _skintokens() -> Component:
    script = autorig_py()
    here = False
    if script.is_file():
        try:
            here = subprocess.run([sys.executable, str(script), "status", "--quick"], capture_output=True,
                                  timeout=60).returncode == 0
        except (OSError, subprocess.SubprocessError):
            pass
    return Component("skintokens", "SkinTokens auto-rig", "model", "fits a skeleton to a character",
                     "MIT code and checkpoints", "https://huggingface.co/VAST-AI/SkinTokens", 5.6, here,
                     str(Path.home() / ".cache" / "blender-kiln" / "skintokens"), None, ["git", "uv"],
                     "" if here else "not set up",
                     installable=not here)


def _acestep() -> Component:
    left = acestep.missing()
    folder = acestep_dir()
    return Component("ace-step", "ACE-Step 1.5", "model", "makes music from a description",
                     "MIT code and weights", f"https://huggingface.co/{acestep.WEIGHTS_REPO}", acestep.DOWNLOAD_GB,
                     not left, str(folder), _used(folder / "checkpoints"), ["git", "uv"], ", ".join(left),
                     installable=bool(left), removable=(folder / acestep.MARKER).is_file(),
                     hint="" if (folder / acestep.MARKER).is_file() or left else
                     "Apollo did not put this checkout here: remove it yourself.")


def _moss() -> Component:
    left = moss.missing()
    here = not left
    return Component("moss-sfx", "MOSS-SoundEffect v2.0", "model",
                     "makes realistic sound effects from a description (Apple Silicon)", "Apache-2.0",
                     f"https://huggingface.co/{moss.WEIGHTS_REPO}", moss.DOWNLOAD_GB, here, str(moss.env_dir()),
                     _used(moss.weights_dir()), ["git", "uv"], ", ".join(left),
                     installable=moss.supported() and not here,
                     hint="The weights are in the Hugging Face cache, which other programs share: remove them "
                          "there." if moss.supported() else "Apple Silicon only.")


def _hunyuan() -> Component:
    agreed = optin.accepted("hunyuan3d")
    left = hunyuan.missing()
    folder = hunyuan.engine_dir()
    return Component("hunyuan3d", "Hunyuan3D 2.0", "model", "another image-to-3D model, not for the EU, UK or South Korea",
                     "Tencent Hunyuan Community License", optin.HUNYUAN3D.licence_url, hunyuan.download_gb(),
                     not left and bool(agreed), str(folder), _used(folder), ["python-packages"],
                     ", ".join(left), installable=bool(agreed) and bool(left), removable=folder.is_dir(),
                     hint="" if agreed else "Off. Agree to the licence before installing.",
                     terms=optin.HUNYUAN3D.terms, agreed=agreed["country"] if agreed else "")


def _sf3d() -> Component:
    """Listed everywhere, so its warning can be approved; installed only where Apollo can set it up."""
    supported = sf3d.platform_name() is not None
    agreed = optin.accepted("sf3d")
    left = sf3d.missing()
    folder = sf3d.engine_dir()
    return Component("sf3d", "Stable Fast 3D", "model", "a quicker, rougher image-to-3D model",
                      "Stability AI Community License", optin.SF3D.licence_url, sf3d.DOWNLOAD_GB,
                      not left and bool(agreed), str(folder), _used(folder), ["git", "uv"], ", ".join(left),
                      installable=supported and bool(agreed) and bool(left), removable=sf3d.ready_marker().is_file(),
                     hint="Apollo sets it up on Apple Silicon and on Linux with an AMD card." if not supported else
                          "The weights are in the Hugging Face cache, which other programs share: remove them there."
                          if agreed else "Off. Agree to the licence before installing.",
                     terms=optin.SF3D.terms, agreed=agreed["country"] if agreed else "")


def _esrgan() -> Component:
    here = esrgan.installed()
    return Component("realesrgan", "Real-ESRGAN x4plus", "model", "upscales the head crop for a hero face",
                     "BSD-3-Clause", "https://github.com/xinntao/Real-ESRGAN", 0.07, here, str(esrgan.folder()),
                     _used(esrgan.folder()), [], "" if here else "weights not downloaded",
                     installable=not here, removable=esrgan.weights().is_file())


def _gltfpack() -> Component:
    found = gltfpack.native()
    other = gltfpack.executable()
    mine = gltfpack.ours().is_file()
    return Component("gltfpack", "gltfpack", "tool", "meshopt and KTX2 copies of finished models, for the web", "MIT",
                     "https://github.com/zeux/meshoptimizer", 0.002, bool(found), found or str(gltfpack.folder()),
                     None, [], "" if found else "the one on this machine cannot write KTX2" if other else "not found",
                     installable=not found and gltfpack.build() is not None, removable=mine,
                     hint="" if found or gltfpack.build() else "No release build for this machine.")


def _validator() -> Component:
    here = gltf_validator.installed()
    node = gltf_validator.node()
    return Component("gltf-validator", "glTF Validator", "tool", "checks a model file against the glTF standard",
                     "Apache-2.0", "https://github.com/KhronosGroup/glTF-Validator", 0.001, here and bool(node),
                     str(gltf_validator.folder()), None, [], "" if here and node else
                     "Node.js not found" if here else "not downloaded",
                     installable=not here, removable=here,
                     hint="" if node else "It runs with Node.js: install that too.")


def _claude_acp() -> Component:
    here = claude_acp.installed()
    return Component("claude-agent-acp", "Claude Code in the chat (claude-agent-acp)", "tool",
                     "lets Claude Code answer in Apollo's chat, with your own Claude sign-in",
                     "Adapter Apache-2.0; Claude Agent SDK and Claude Code: Anthropic's terms, not open source",
                     "https://www.npmjs.com/package/@agentclientprotocol/claude-agent-acp", claude_acp.SIZE_GB,
                     here, str(claude_acp.folder()), _used(claude_acp.folder()) if here else None, ["node"],
                     "" if here else "not downloaded", installable=not here,
                     removable=claude_acp.ours().is_file(),
                     hint=f"Needs Node.js {claude_acp.NODE_MAJOR} or newer. Anthropic's terms: "
                          "https://code.claude.com/docs/en/legal-and-compliance")


def _usd_check() -> Component:
    here = usd_check.installed()
    return Component("usd-check", "USDZ checker (usd-core)", "tool",
                     "checks a USDZ export against Apple's AR Quick Look rules", "TOST-1.0",
                     "https://pypi.org/project/usd-core/", usd_check.SIZE_GB, here, str(usd_check.folder()),
                     _used(usd_check.folder()) if here else None, ["uv"], "" if here else "not downloaded",
                     installable=not here, removable=here)


def _sdcpp() -> list[Component]:
    """FLUX.2 Klein without MLX: offered where MFLUX does not run, and shown once installed."""
    here = sdcpp.installed()
    if sys.platform == "darwin" and not here:
        return []
    return [Component("flux2-sdcpp", "FLUX.2 klein 4B (stable-diffusion.cpp)", "model",
                      "draws concept, back and skin pictures without MLX", "MIT engine, Apache-2.0 weights",
                      "https://github.com/leejet/stable-diffusion.cpp", sdcpp.download_gb(), here,
                      str(sdcpp.folder()), _used(sdcpp.folder()), [], "" if here else "not downloaded",
                      installable=not here and sdcpp.build() is not None,
                      removable=sdcpp.weights() is not None,
                      hint="" if here or sdcpp.build() else "No release build for this machine.")]


def _qwen() -> Component:
    agreed = optin.accepted("qwen-image")
    here = sdcpp.installed("qwen")
    have = all(sdcpp.path_of(f[3]).is_file() for f in sdcpp.QWEN)
    return Component("qwen-image", "Qwen-Image 2.1", "model", "a second picture model, on stable-diffusion.cpp",
                     "Qwen Research License", optin.QWEN_IMAGE.licence_url, sdcpp.download_gb(model="qwen"),
                     here and bool(agreed), str(sdcpp.folder()), _used(sdcpp.folder() / "models"), [],
                     "" if here else "not downloaded",
                     installable=bool(agreed) and not here and sdcpp.build() is not None, removable=have,
                     hint="" if agreed else "Off. Approve the licence before installing.",
                     terms=optin.QWEN_IMAGE.terms, agreed=agreed["country"] if agreed else "")


def _unimate() -> Component:
    """Listed everywhere, so its warning can be approved; its setup is a shell wrapper, so not on Windows."""
    agreed = optin.accepted("unimate")
    home = unimate_home()
    here = (home / "kiln-install.json").is_file()
    supported = sys.platform != "win32"
    return Component("unimate", "UniMate text-to-motion", "model", "motion from a description, on any rig",
                     "MIT code, CC BY-NC 4.0 weights (non-commercial)", optin.UNIMATE.licence_url, UNIMATE_GB,
                     here and bool(agreed), str(home), None, ["git", "uv", "blender"],
                     "" if here else "not set up", installable=supported and bool(agreed) and not here,
                     hint="Not set up on Windows." if not supported else
                          "" if agreed else "Off. Approve the licence before installing.",
                     terms=optin.UNIMATE.terms, agreed=agreed["country"] if agreed else "")


def _ai_python() -> str | None:
    exe = mlx_venv_python()
    return None if exe == "python" else exe        # never the system's own Python


def _venv_command() -> list[str]:
    uv = locate.find("uv", env_var="APOLLO_UV")
    if uv:
        return [uv, "venv", "--seed", "--python", AI_PYTHON_VERSION, str(ai_env_dir())]
    return [sys.executable, "-m", "venv", str(ai_env_dir())]


def _python_env() -> Component:
    exe = _ai_python()
    folder = ai_env_dir()
    taken = exe is None and folder.exists() and any(folder.iterdir())
    return Component("python-env", "AI Python environment", "python", "a separate Python for the picture tools",
                     "Python: PSF License", "https://www.python.org/", None, exe is not None,
                     str(Path(exe).parent.parent if exe else folder),
                     missing="" if exe else "not created", installable=exe is None and not taken,
                     hint=f"{folder} exists but holds no Python: move it away first." if taken else "",
                     command="" if exe else " ".join(_venv_command()))


def missing_python() -> list[str] | None:
    """Packages the AI environment lacks, or None when there is no such environment."""
    exe = _ai_python()
    if not exe:
        return None
    code = f"import importlib.util as u; print(','.join(m for m in {list(PYTHON)!r} if not u.find_spec(m)))"
    try:
        done = subprocess.run([exe, "-c", code], capture_output=True, text=True, timeout=60, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    return [PYTHON[m] for m in done.stdout.strip().split(",") if m]


def _python() -> Component:
    missing = missing_python()
    return Component("python-packages", "AI Python packages", "python",
                     "what the picture tools run on: " + ", ".join(PYTHON.values()), "each package's own",
                     "https://pypi.org", None, missing == [], _ai_python() or "", None, ["python-env"],
                     "no AI environment" if missing is None else ", ".join(missing),
                     installable=missing != [])


def _tools() -> list[Component]:
    out = []
    for cid, (name, purpose, url, licence) in TOOLS.items():
        found = locate.find(cid, env_var=f"APOLLO_{cid.upper()}")
        argv = None if found else system_packages.command(cid)
        out.append(Component(cid, name, "tool", purpose, licence, url, installed=bool(found), location=found or "",
                             missing="" if found else "not found on this machine", installable=argv is not None,
                             hint="" if found or argv else system_packages.why_not(cid),
                             command=" ".join(argv or [])))
    return out


def warnings() -> dict:
    """Every licence warning there is to approve: the listed ones, and any provider with limited rights."""
    from tools.core.providers import approval_needed, default_registry

    found = dict(optin.OPT_INS)
    for provider in default_registry().all():
        needed = approval_needed(provider)
        if needed:
            found.setdefault(needed.id, needed)
    return found


def _warned(listed: list[Component]) -> list[Component]:
    """Rows for warnings no other component carries, so they can be approved on the same page."""
    have = {c.id for c in listed}
    out = []
    for oid, warning in warnings().items():
        if oid in have or oid in optin.OPT_INS:
            continue
        agreed = optin.accepted(oid)
        out.append(Component(oid, warning.name, "model", "needs your approval before it runs", "limited rights",
                             warning.licence_url, installed=bool(agreed), terms=warning.terms,
                             agreed=agreed["country"] if agreed else ""))
    return out


def catalog() -> list[Component]:
    listed = [*_engine_models(), _hunyuan(), _sf3d(), *_hub_models(), *_sdcpp(), _qwen(), _acestep(), _moss(), _esrgan(), _skintokens(), *_tools(), _gltfpack(), _validator(), _usd_check(), _claude_acp(), _unimate(),
            _python_env(), _python()]
    return [*listed, *_warned(listed)]


def get(component_id: str) -> Component:
    for c in catalog():
        if c.id == component_id:
            return c
    raise KeyError(f"no component {component_id!r}")


def _command(c: Component) -> list[str]:
    """The argv that installs `c`; its output is the progress log."""
    if c.id in ("pixal3d", "pixal3d-multiview", "trellis2"):
        flags = {"pixal3d-multiview": ["--multiview"], "trellis2": ["--trellis"]}.get(c.id, [])
        return [sys.executable, "-u", "-m", "tools.core.pixal3d_setup", "--yes", *flags]
    if c.id == "moss-sfx":
        return [sys.executable, "-u", "-m", "tools.core.moss_setup", "--yes"]
    if c.id == "ace-step":
        return [sys.executable, "-u", "-m", "tools.core.acestep_setup", "--yes"]
    if c.id == "realesrgan":
        return [sys.executable, "-u", "-m", "tools.core.realesrgan_setup", "--yes"]
    if c.id == "sf3d":
        return [sys.executable, "-u", "-m", "tools.core.sf3d_setup", "--yes"]
    if c.id == "flux2-sdcpp":
        return [sys.executable, "-u", "-m", "tools.core.sdcpp_setup", "--yes"]
    if c.id == "qwen-image":
        return [sys.executable, "-u", "-m", "tools.core.sdcpp_setup", "--yes", "--qwen"]
    if c.id == "gltfpack":
        return [sys.executable, "-u", "-m", "tools.core.gltfpack_setup", "--yes"]
    if c.id == "usd-check":
        return [sys.executable, "-u", "-m", "tools.core.usd_check_setup", "--yes"]
    if c.id == "claude-agent-acp":
        return [sys.executable, "-u", "-m", "tools.core.claude_acp_setup", "--yes"]
    if c.id == "gltf-validator":
        return [sys.executable, "-u", "-m", "tools.core.gltf_validator_setup", "--yes"]
    if c.id == "hunyuan3d":
        return [sys.executable, "-u", "-m", "tools.core.hunyuan_setup", "--yes"]
    if c.id in HUB:
        repo, revision, patterns = HUB[c.id]
        code = ("import sys; from huggingface_hub import snapshot_download; "
                f"print(snapshot_download({repo!r}, revision={revision!r}, allow_patterns={patterns!r}))")
        return [mlx_venv_python(), "-u", "-c", code]
    if c.id == "skintokens":
        return [sys.executable, "-u", str(autorig_py()), "setup", "--yes"]
    if c.id == "python-env":
        return _venv_command()
    if c.id == "python-packages":
        uv = locate.find("uv", env_var="APOLLO_UV")
        pip = [uv, "pip", "install", "--python", mlx_venv_python()] if uv else [
            mlx_venv_python(), "-m", "pip", "install"]
        return [*pip, *(missing_python() or [])]
    if c.id == "unimate":
        return [sys.executable, "-u", str(KILN / "unimate.py"), "setup"]
    if c.id in system_packages.PACKAGES:
        argv = system_packages.command(c.id)
        if argv:
            return argv
    raise RuntimeError(f"Apollo does not install {c.name}: {c.hint or c.source}")


def install(component_id: str) -> Component:
    c = get(component_id)
    if not c.installable:
        if c.installed:
            return c
        raise RuntimeError(f"Apollo does not install {c.name}: {c.hint or c.source}")
    for need in c.needs:
        if not get(need).installed:
            raise RuntimeError(f"install {get(need).name} first")
    if c.size_gb:
        base = Path(c.location)
        while not base.exists():
            base = base.parent
        free = shutil.disk_usage(base).free / 1e9
        if not c.installed and free < c.size_gb + HEADROOM_GB:
            raise RuntimeError(f"{c.name} needs {c.size_gb:g} GB and {free:.0f} GB is free")
    env = os.environ.copy()
    env["HOMEBREW_NO_INSTALLED_DEPENDENTS_CHECK"] = "1"     # brew must not upgrade other programs
    if c.id in HUB:
        env.pop("HF_HUB_OFFLINE", None)
        env.pop("HF_HOME", None)          # the cache the providers read
    if c.id == "unimate" and get("blender").location:
        env["BLENDER"] = get("blender").location
    # One install at a time: two would write the same files and build the same engine.
    with FileLock(pixal.engine_dir().parent / ".install.lock"):
        # No input: a password or licence prompt fails and shows in the log instead of hanging.
        subprocess.run(_command(c), check=True, env=env, stdin=subprocess.DEVNULL,
                       cwd=Path(__file__).resolve().parents[2])
    return get(component_id)


def remove(component_id: str) -> Component:
    """Delete a model set Apollo downloaded. Files it shares with another set stay with that one."""
    c = get(component_id)
    if not c.removable:
        raise RuntimeError(f"Apollo does not remove {c.name}: {c.hint or 'it was not installed by Apollo'}")
    folder = Path(c.location).resolve()
    if c.id == "realesrgan":
        esrgan.weights().unlink()          # only the file Apollo downloaded, never its folder
        return get(component_id)
    if c.id == "sf3d":
        if folder != sf3d.engine_dir().resolve() or not sf3d.ready_marker().is_file():
            raise RuntimeError(f"{folder} is not a Stable Fast 3D folder Apollo made: not removed")
        shutil.rmtree(folder)
        return get(component_id)
    if c.id == "flux2-sdcpp":
        if folder != sdcpp.folder().resolve():
            raise RuntimeError(f"{folder} is not the folder Apollo made: not removed")
        sdcpp.remove_weights()             # the weights; the small engine stays
        return get(component_id)
    if c.id == "qwen-image":
        sdcpp.remove_weights("qwen")
        return get(component_id)
    if c.id == "gltfpack":
        gltfpack.ours().unlink()           # only the file Apollo downloaded
        return get(component_id)
    if c.id == "usd-check":
        usd_check.remove()
        return get(component_id)
    if c.id == "claude-agent-acp":
        claude_acp.remove()
        return get(component_id)
    if c.id == "gltf-validator":
        for name in gltf_validator.FILES:      # only the files Apollo wrote
            (gltf_validator.folder() / name).unlink(missing_ok=True)
        return get(component_id)
    if c.id == "ace-step":
        shutil.rmtree(folder)         # only a checkout Apollo made (it left its marker there)
        return get(component_id)
    if c.id == "hunyuan3d":
        if folder != hunyuan.engine_dir().resolve() or not (folder / "source" / ".git").is_dir():
            raise RuntimeError(f"{folder} is not a Hunyuan3D folder Apollo made: not removed")
    elif folder.parent != (pixal.engine_dir() / "models").resolve():
        raise RuntimeError(f"{folder} is outside Apollo's model folder: not removed")
    shutil.rmtree(folder)
    return get(component_id)
