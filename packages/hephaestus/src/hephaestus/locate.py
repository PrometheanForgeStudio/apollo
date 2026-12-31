"""Find external programs on Windows, Linux and macOS: env override, PATH, then usual install places."""

from __future__ import annotations

import glob
import os
import shutil
import sys
from pathlib import Path


def _candidates(name: str) -> list[str]:
    home = str(Path.home())
    if name == "brew":
        return ["/opt/homebrew/bin/brew", "/usr/local/bin/brew", "/home/linuxbrew/.linuxbrew/bin/brew"]
    if name == "uv":
        return [os.path.join(home, ".local", "bin", "uv.exe" if sys.platform.startswith("win") else "uv")]
    if sys.platform == "darwin":
        return {
            "blender": ["/Applications/Blender.app/Contents/MacOS/Blender",
                        f"{home}/Applications/Blender.app/Contents/MacOS/Blender"],
            "godot": ["/Applications/Godot.app/Contents/MacOS/Godot",
                      f"{home}/Applications/Godot.app/Contents/MacOS/Godot"],
            "love": ["/Applications/love.app/Contents/MacOS/love",
                     f"{home}/Applications/love.app/Contents/MacOS/love"],
        }.get(name, [])
    if sys.platform.startswith("win"):
        pf = [os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", "")]
        local = os.environ.get("LOCALAPPDATA", "")
        return {
            "blender": [p for base in pf if base for p in
                        sorted(glob.glob(os.path.join(base, "Blender Foundation", "Blender*", "blender.exe")), reverse=True)]
                       + [os.path.join(local, "Programs", "Blender Foundation", "Blender", "blender.exe")],
            "godot": sorted(glob.glob(os.path.join(local, "Godot", "Godot*_console.exe")), reverse=True)
                     + sorted(glob.glob(os.path.join(home, "scoop", "apps", "godot", "current", "godot*.exe"))),
        }.get(name, [])
    return {
        "blender": ["/snap/bin/blender", "/var/lib/flatpak/exports/bin/org.blender.Blender",
                    f"{home}/.local/share/flatpak/exports/bin/org.blender.Blender"],
        "godot": ["/snap/bin/godot", "/var/lib/flatpak/exports/bin/org.godotengine.Godot",
                  f"{home}/.local/share/flatpak/exports/bin/org.godotengine.Godot"],
    }.get(name, [])


def find(name: str, env_var: str | None = None, aliases: tuple[str, ...] = ()) -> str | None:
    """Path to the program, or None. `env_var` (e.g. APOLLO_BLENDER) wins when set."""
    if env_var and os.environ.get(env_var):
        p = os.path.expanduser(os.environ[env_var])
        return p if os.path.exists(p) else None
    for n in (name, *aliases):
        hit = shutil.which(n)
        if hit:
            return hit
    for c in _candidates(name):
        if c and os.path.exists(c):
            return c
    return None
