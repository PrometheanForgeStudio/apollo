"""Programs: the machine's own, and the small ones Apollo downloads."""

from __future__ import annotations

import sys
from pathlib import Path

from muse import (
    claude_acp_setup, gltf_validator_setup, gltfpack_setup, kimodo_setup, pdf_setup, usd_check_setup, vision_setup)
from hephaestus import locate, system_packages
from hephaestus.components.model import Component, Recipe, setup_module, used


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
    "go": ("Go", "tests and builds Ebitengine games", "https://go.dev/dl/", "BSD-3-Clause"),
    "cargo": ("Rust (Cargo)", "tests and builds Bevy games", "https://rustup.rs", "Apache-2.0 or MIT"),
    "love": ("LÖVE", "tests LÖVE games", "https://love2d.org", "zlib"),
    "rojo": ("Rojo", "builds Roblox place files", "https://rojo.space/docs/v7/getting-started/installation/",
             "MPL-2.0"),
    "bob": ("Defold's bob.jar", "builds Defold games (set APOLLO_BOB to the file)",
            "https://defold.com/manuals/bob/", "Defold License"),
    "java": ("Java", "runs Defold's bob.jar", "https://adoptium.net", "GPL-2.0 with Classpath Exception"),
}


def system_tools() -> list[Component]:
    out = []
    for cid, (name, purpose, url, licence) in TOOLS.items():
        found = locate.find(cid, env_var=f"APOLLO_{cid.upper()}")
        argv = None if found else system_packages.command(cid)
        out.append(Component(cid, name, "tool", purpose, licence, url, installed=bool(found), location=found or "",
                             missing="" if found else "not found on this machine", installable=argv is not None,
                             hint="" if found or argv else system_packages.why_not(cid),
                             command=" ".join(argv or [])))
    return out


def gltfpack_tool() -> Component:
    found = gltfpack_setup.native()
    other = gltfpack_setup.executable()
    mine = gltfpack_setup.ours().is_file()
    return Component("gltfpack", "gltfpack", "tool", "meshopt and KTX2 copies of finished models, for the web", "MIT",
                     "https://github.com/zeux/meshoptimizer", 0.002, bool(found), found or str(gltfpack_setup.folder()),
                     None, [], "" if found else "the one on this machine cannot write KTX2" if other else "not found",
                     installable=not found and gltfpack_setup.build() is not None, removable=mine,
                     hint="" if found or gltfpack_setup.build() else "No release build for this machine.")


def validator() -> Component:
    here = gltf_validator_setup.installed()
    node = gltf_validator_setup.node()
    return Component("gltf-validator", "glTF Validator", "tool", "checks a model file against the glTF standard",
                     "Apache-2.0", "https://github.com/KhronosGroup/glTF-Validator", 0.001, here and bool(node),
                     str(gltf_validator_setup.folder()), None, [], "" if here and node else
                     "Node.js not found" if here else "not downloaded",
                     installable=not here, removable=here,
                     hint="" if node else "It runs with Node.js: install that too.")


def claude_chat() -> Component:
    here = claude_acp_setup.installed()
    return Component("claude-agent-acp", "Claude Code in the chat (claude-agent-acp)", "tool",
                     "lets Claude Code answer in Apollo's chat, with your own Claude sign-in",
                     "Adapter Apache-2.0; Claude Agent SDK and Claude Code: Anthropic's terms, not open source",
                     "https://www.npmjs.com/package/@agentclientprotocol/claude-agent-acp", claude_acp_setup.SIZE_GB,
                     here, str(claude_acp_setup.folder()), used(claude_acp_setup.folder()) if here else None, ["node"],
                     "" if here else "not downloaded", installable=not here,
                     removable=claude_acp_setup.ours().is_file(),
                     hint=f"Needs Node.js {claude_acp_setup.NODE_MAJOR} or newer. Anthropic's terms: "
                          "https://code.claude.com/docs/en/legal-and-compliance")


def usdz_checker() -> Component:
    here = usd_check_setup.installed()
    return Component("usd-check", "USDZ checker (usd-core)", "tool",
                     "checks a USDZ export against Apple's AR Quick Look rules", "TOST-1.0",
                     "https://pypi.org/project/usd-core/", usd_check_setup.SIZE_GB, here, str(usd_check_setup.folder()),
                     used(usd_check_setup.folder()) if here else None, ["uv"], "" if here else "not downloaded",
                     installable=not here, removable=here)


def pdf_reader() -> Component:
    here = pdf_setup.installed()
    return Component("pdf-reader", "PDF reader (pypdfium2)", "tool", "reads a PDF's text and pictures its pages",
                     "BSD-3-Clause or Apache-2.0, with PDFium's bundled licences",
                     "https://pypi.org/project/pypdfium2/", pdf_setup.SIZE_GB, here, str(pdf_setup.folder()),
                     used(pdf_setup.folder()) if here else None, ["uv"], "" if here else "not downloaded",
                     installable=not here, removable=here)


def vision() -> Component:
    here = not vision_setup.missing()
    return Component("vision", "Vision (Metric3D, MediaPipe pose)", "model",
                     "estimates depth and normals, and reads body pose from pictures and videos",
                     "BSD-2-Clause and Apache-2.0; the model files' own terms not fully verified",
                     "https://github.com/YvanYin/Metric3D", vision_setup.DOWNLOAD_GB, here, str(vision_setup.folder()),
                     used(vision_setup.folder()) if here else None, ["uv"], "" if here else "not downloaded",
                     installable=not here, removable=here)


def kimodo() -> Component:
    here = not kimodo_setup.missing()
    return Component("kimodo", "Text to motion (Kimodo)", "model", "makes a person's movement from a description",
                     "NVIDIA Open Model License (motion), Apache-2.0 (text encoder)",
                     "https://github.com/ch1ppyone/kimodo-mlx", kimodo_setup.DOWNLOAD_GB, here,
                     str(kimodo_setup.folder()), used(kimodo_setup.folder()) if here else None, ["uv"],
                     "" if here else "not downloaded", installable=not here and sys.platform == "darwin",
                     removable=here)


def _package_manager(c: Component) -> list[str]:
    if c.id in system_packages.PACKAGES:
        argv = system_packages.command(c.id)
        if argv:
            return argv
    raise RuntimeError(f"Apollo does not install {c.name}: {c.hint or c.source}")


# The recipe of every component without one of its own.
SYSTEM = Recipe(_package_manager)


def _remove_validator(c: Component, folder: Path) -> None:
    for name in gltf_validator_setup.FILES:      # only the files Apollo wrote
        (gltf_validator_setup.folder() / name).unlink(missing_ok=True)


RECIPES = {
    # only the file Apollo downloaded
    "gltfpack": Recipe(setup_module("gltfpack_setup"), lambda c, folder: gltfpack_setup.ours().unlink()),
    "gltf-validator": Recipe(setup_module("gltf_validator_setup"), _remove_validator),
    "usd-check": Recipe(setup_module("usd_check_setup"), lambda c, folder: usd_check_setup.remove()),
    "claude-agent-acp": Recipe(setup_module("claude_acp_setup"), lambda c, folder: claude_acp_setup.remove()),
    "vision": Recipe(setup_module("vision_setup"), lambda c, folder: vision_setup.remove()),
    "kimodo": Recipe(setup_module("kimodo_setup"), lambda c, folder: kimodo_setup.remove()),
    "pdf-reader": Recipe(setup_module("pdf_setup"), lambda c, folder: pdf_setup.remove()),
}
