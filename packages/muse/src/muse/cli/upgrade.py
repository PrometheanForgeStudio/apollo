"""`apollo upgrade`: installed tools against the supported minimums."""

from __future__ import annotations

import argparse
import re
import subprocess

from hephaestus.cli.output import emit

NAME = "upgrade"
ORDER = 130  # place in `--help`


def add(subparsers) -> None:
    upg = subparsers.add_parser(
        "upgrade", help="Upgrade guidance: check installed tools against the supported minimums"
    )
    usub = upg.add_subparsers(dest="upgrade_cmd", required=True)
    uc = usub.add_parser("check", help="Compare installed tool versions against DEVELOPMENT.md minimums")
    uc.add_argument("--json", action="store_true", help="Print result as JSON")


# Minimums from docs/DEVELOPMENT.md §1. Keep them in code so they can be unit-tested.
UPGRADE_MINIMUMS = {
    "node": ("20.0.0", "Node.js runtime for the web app"),
    "python": ("3.11.0", "Python runtime for the backend tools"),
    "blender": ("4.2.0", "Blender headless for processing and rigging"),
    "godot": ("4.3.0", "Godot headless for the import check"),
    "ffmpeg": (None, "ffmpeg/ffprobe for audio processing"),
}

_UPGRADE_TOOL_COMMANDS = {
    "node": ["node", "--version"],
    "python": ["python3", "--version"],
    "blender": ["blender", "--version"],
    "godot": ["godot", "--version"],
    "ffmpeg": ["ffmpeg", "-version"],
}


def _parse_version(text: str) -> tuple[int, ...] | None:
    """Pull the leading dotted-integer version (e.g. '4.7.2' from '4.7.2.stable...')."""
    m = re.search(r"(\d+(?:\.\d+){0,3})", text)
    if not m:
        return None
    return tuple(int(part) for part in m.group(1).split("."))


def _version_ok(installed: tuple[int, ...] | None, minimum: tuple[int, ...] | None) -> bool:
    if minimum is None:
        return installed is not None
    if installed is None:
        return False
    return installed >= minimum


def _tool_entry(name: str) -> dict:
    minimum_str, _purpose = UPGRADE_MINIMUMS[name]
    minimum = tuple(int(p) for p in minimum_str.split(".")) if minimum_str else None
    installed_str = None
    installed_tuple = None
    source = "not found"
    try:
        cmd = _UPGRADE_TOOL_COMMANDS[name]
        from hephaestus.locate import find

        exe = find(cmd[0])
        if exe:
            out = subprocess.run([exe, cmd[1]], capture_output=True, text=True, timeout=15)
            text = (out.stdout or out.stderr or "").strip()
            source = f"{exe} --{cmd[1]}"
            installed_tuple = _parse_version(text)
            installed_str = text.splitlines()[0] if text else None
    except Exception as exc:  # pragma: no cover - defensive
        source = f"error: {exc}"
    minimum_display = minimum_str or "any"
    ok = _version_ok(installed_tuple, minimum)
    return {
        "tool": name,
        "minimum": minimum_display,
        "installed": installed_str,
        "installed_parsed": [int(p) for p in installed_tuple] if installed_tuple else None,
        "source": source,
        "ok": ok,
    }


def run(args: argparse.Namespace) -> int:
    from hephaestus.hardware import probe

    hw = probe()
    results = [_tool_entry(name) for name in UPGRADE_MINIMUMS]
    ok_all = all(r["ok"] for r in results)

    out = {
        "ok": ok_all,
        "machine": {
            "os": hw.os,
            "os_version": hw.os_version,
            "arch": hw.arch,
            "cpu": hw.cpu,
            "memory_gb": hw.memory_gb,
            "python": hw.python,
        },
        "tools": results,
        "minimums_source": "docs/DEVELOPMENT.md §1",
    }
    if args.json:
        emit(out, True, "")
        return 0 if ok_all else 1

    lines = ["Apollo upgrade guidance (minimums from docs/DEVELOPMENT.md §1)"]
    worst = max(len(r["tool"]) for r in results)
    for r in results:
        mark = "✓" if r["ok"] else "✗"
        inst = r["installed"] or "not found"
        lines.append(f"  {mark} {r['tool']:<{worst}} minimum {r['minimum']:<10} installed {inst}")
    lines.append("")
    lines.append("All minimums met." if ok_all else "Some minimums are not met — see the ✗ entries above.")
    emit(out, False, "\n".join(lines))
    return 0 if ok_all else 1
