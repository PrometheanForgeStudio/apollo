"""Add-ons: someone else's repository with an `addon.json`, pinned to one commit, run on this machine.

    python -m tools addon add <git url>@<40-hex commit> [--yes]   (without --yes: only the plan)
    python -m tools addon list | remove <id>

An add-on runs its own code with your account, so nothing is installed until a person has seen the
plan and said yes. Its tools are run through the asset pipeline (source "addon"), which keeps the
licence record. A list of add-ons is used only if APOLLO_ADDONS_INDEX names one (a file or https URL).
Adapted from image-to-3dlab's addon_install.py (Apache-2.0, commit 019edc4).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from hephaestus.lib import addon_manifest as manifests

RECORD = ".addon-install.json"
_TARGET = re.compile(r"(.+)@([0-9a-f]{40})")


def folder() -> Path:
    override = os.environ.get("APOLLO_ADDONS_DIR")
    return Path(override).expanduser() if override else Path.home() / "apollo" / "addons"


def listings() -> list:
    """The configured add-on list, or nothing."""
    index = os.environ.get("APOLLO_ADDONS_INDEX")
    if not index:
        return []
    if index.startswith("https://"):
        with urllib.request.urlopen(index, timeout=30) as response:
            text = response.read().decode("utf-8")
    else:
        text = Path(index).expanduser().read_text(encoding="utf-8")
    return manifests.read_registry(json.loads(text))


def manifest_of(addon_id: str) -> manifests.Manifest:
    manifests.validate_addon_id(addon_id)
    path = folder() / addon_id / "addon.json"
    if not path.is_file():
        raise ValueError(f"the add-on {addon_id!r} is not installed")
    return manifests.read_manifest(path)


def record_of(addon_id: str) -> dict:
    manifests.validate_addon_id(addon_id)
    return json.loads((folder() / addon_id / RECORD).read_text(encoding="utf-8"))


def installed() -> list[dict]:
    out = []
    for path in sorted(folder().iterdir()) if folder().is_dir() else []:
        if path.name.startswith(".") or not (path / RECORD).is_file():
            continue
        try:
            manifest, record = manifest_of(path.name), record_of(path.name)
        except (OSError, ValueError):
            continue
        out.append({"id": manifest.id, "name": manifest.name, "version": manifest.version,
                    "author": manifest.author["name"], "licence": manifest.licence, "summary": manifest.summary,
                    "runs": manifest.runs, "tier": manifests.tier_from_install(record), "repo": record["repo"],
                    "commit": record["commit"],
                    "tools": [{"id": t.id, "label": t.label, "hint": t.hint, "makes": t.makes,
                               "inputs": [{"id": i.id, "type": i.type, "label": i.label, "optional": i.optional,
                                           "choices": list(i.choices or ())} for i in t.inputs]}
                              for t in manifest.tools]})
    return out


def _remove_tree(path: Path) -> None:
    def writable(func, target, _):       # Windows leaves git objects read-only
        os.chmod(target, stat.S_IWRITE)
        func(target)
    if path.exists():
        shutil.rmtree(path, onerror=writable)


def _git(*args: str, cwd: Path) -> str:
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_ALLOW_PROTOCOL": "https:ssh:file"}
    done = subprocess.run(["git", *args], cwd=cwd, env=env, capture_output=True, text=True, timeout=600)
    if done.returncode:
        raise ValueError(f"git {args[0]} failed: {done.stderr.strip()[-300:]}")
    return done.stdout.strip()


def _target(source: str) -> tuple[str, str, str]:
    """(repository, commit, tier) for `url@commit`, or for an id on the configured list."""
    match = _TARGET.fullmatch(source.strip())
    if match:
        repo, commit = match[1], match[2]
        listed = next((e for e in listings() if e.repo == repo and e.commit == commit), None)
        return repo, commit, listed.tier if listed else "unknown"
    listed = next((e for e in listings() if e.id == source.strip()), None)
    if listed is None:
        raise ValueError("give <git url>@<40-character commit>, or an id from the APOLLO_ADDONS_INDEX list")
    return listed.repo, listed.commit, listed.tier


def add(source: str, confirm: bool = False) -> dict:
    """The install plan; with `confirm`, install it and run its setup command."""
    repo, commit, tier = _target(source)
    if repo.startswith("-"):
        raise ValueError("that is not a repository address")
    folder().mkdir(parents=True, exist_ok=True)
    temp = Path(tempfile.mkdtemp(prefix=".install-", dir=folder()))
    try:
        _git("clone", "--quiet", "--no-checkout", "--", repo, str(temp), cwd=folder())
        _git("checkout", "--quiet", "--detach", commit, cwd=temp)
        if _git("rev-parse", "HEAD", cwd=temp) != commit:
            raise ValueError("the checkout is not the pinned commit")
        manifest = manifests.read_manifest(temp / "addon.json")
        warning = ("This add-on runs code on this machine." if manifest.runs == "local" else
                   "This add-on uses the cloud: your models and pictures leave this machine.")
        plan = {"id": manifest.id, "name": manifest.name, "version": manifest.version,
                "author": manifest.author["name"], "licence": manifest.licence, "runs": manifest.runs,
                "setup": list(manifest.setup), "tier": tier, "source": f"{repo}@{commit}",
                "models": [{k: str(m.get(k, "")) for k in ("name", "licence", "size")} for m in manifest.models],
                "warning": f"{warning} {manifests.TIER_SENTENCES[tier]}"}
        if not confirm:
            return {"installed": False, "plan": plan}
        dest = folder() / manifest.id
        _remove_tree(dest)
        temp.rename(dest)
        (dest / RECORD).write_text(json.dumps(
            {"id": manifest.id, "repo": repo, "commit": commit, "tier": tier,
             "installed_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}, indent=2), encoding="utf-8")
        if manifest.setup:
            done = subprocess.run(manifest.setup, cwd=dest, env={**os.environ, "HF_HUB_OFFLINE": "1"},
                                  stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=1800)
            if done.returncode:
                _remove_tree(dest)
                raise ValueError(f"its setup failed: {(done.stderr or done.stdout).strip()[-300:]}")
        return {"installed": True, "plan": plan}
    finally:
        _remove_tree(temp)


def remove(addon_id: str) -> None:
    manifest_of(addon_id)
    _remove_tree(folder() / addon_id)


def parse_lines(text: str | None) -> dict[str, str]:
    """"height=1.2" per line -> {"height": "1.2"}."""
    out = {}
    for line in (text or "").splitlines():
        if not line.strip():
            continue
        key, sep, value = line.partition("=")
        if not sep:
            raise ValueError(f"add-on inputs are one name=value per line, not {line!r}")
        out[key.strip()] = value.strip()
    return out


def tool_of(addon_id: str, tool_id: str):
    manifest = manifest_of(addon_id)
    tool = next((t for t in manifest.tools if t.id == tool_id), None)
    if tool is None:
        raise ValueError(f"{addon_id} has no tool {tool_id!r}; it has: {', '.join(t.id for t in manifest.tools)}")
    if tool.makes != "glb":
        raise ValueError(f"Apollo takes GLB results only; {tool_id} makes {tool.makes}")
    return manifest, tool
