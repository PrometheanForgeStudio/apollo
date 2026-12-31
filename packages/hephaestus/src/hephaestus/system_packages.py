"""The command that installs a system program with the machine's own package manager.

Homebrew on macOS and Linux, winget on Windows. Nothing here needs administrator rights typed into
Apollo, and Apollo never installs a package manager itself: that means running a downloaded script.
"""

from __future__ import annotations

import sys

from hephaestus import locate

# id: (brew arguments, brew casks are macOS only, winget package id)
PACKAGES = {
    "blender": (["--cask", "blender"], True, "BlenderFoundation.Blender"),
    "godot": (["--cask", "godot"], True, "GodotEngine.GodotEngine"),
    "ffmpeg": (["ffmpeg"], False, "Gyan.FFmpeg"),
    "git": (["git"], False, "Git.Git"),
    "node": (["node"], False, "OpenJS.NodeJS.LTS"),
    "cmake": (["cmake"], False, "Kitware.CMake"),
    "uv": (["uv"], False, "astral-sh.uv"),
    # No winget id: not checked on Windows.
    "go": (["go"], False, None),
    "cargo": (["rust"], False, None),
    "rojo": (["rojo"], False, None),
}


def command(name: str) -> list[str] | None:
    """The argv that installs `name` here, or None when there is no way to from the app."""
    if name not in PACKAGES:
        return None
    args, mac_only, winget_id = PACKAGES[name]
    if sys.platform.startswith("win"):
        if not winget_id:
            return None
        winget = locate.find("winget", env_var="APOLLO_WINGET")
        return [winget, "install", "--exact", "--id", winget_id, "--source", "winget",
                "--disable-interactivity"] if winget else None
    brew = locate.find("brew", env_var="APOLLO_BREW")
    if not brew or (mac_only and sys.platform != "darwin"):
        return None
    return [brew, "install", *args]


def why_not(name: str) -> str:
    package = PACKAGES.get(name)
    if not package or (sys.platform.startswith("win") and not package[2]):
        return "Install it yourself from its download page; Apollo has no installer for it here."
    if sys.platform.startswith("win"):
        return "winget was not found: install it from the Microsoft Store (App Installer), or install this yourself."
    if sys.platform == "darwin":
        return "Install Homebrew (https://brew.sh) to install this from here, or install it yourself."
    if PACKAGES[name][1]:
        return "Install it yourself from its download page; Apollo has no installer for it on Linux."
    return f"Install it with your system's package manager (it needs administrator rights): {name}"
