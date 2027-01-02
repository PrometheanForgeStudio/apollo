"""Catalogs: things other people wrote, installed from a Git address and kept up to date.

Each kind of thing registers a `Kind` that says what a fetched folder holds. The rest is the
same for all: a person looks at what was fetched and installs it; updates then come in by
themselves, with the one before kept to go back to. An update that changes the licence waits
for the person. Nothing here runs anything it fetched.

    <data>/catalog/<kind>/<name>/            the files
    <data>/catalog/<kind>/<name>.previous/   the ones before the last update
    <data>/catalog/<kind>/<name>.json        where they came from and what was installed
"""

from __future__ import annotations

import difflib
import hashlib
import json
import logging
import re
import shutil
import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from prometheus import sources
from prometheus.sources import SourceError

NAME = r"^[a-z0-9][a-z0-9-]{0,63}$"
MAX_BYTES = 200 * 1024 * 1024
MAX_FILES = 5000
LICENCE_FILE = re.compile(r"(LICEN[CS]E|COPYING|NOTICE)([.-].*)?", re.IGNORECASE)

log = logging.getLogger(__name__)

_lock = threading.Lock()


class Entry(BaseModel):
    """One thing of an item: a skill of a repository of skills, say."""

    name: str
    description: str = ""
    path: str = ""
    """Its folder in the item's files."""
    type: Literal["skill", "mcp", "left-out"] = "skill"
    """"left-out": something the repository has that the app has no use for."""
    config: dict = {}
    """How to start or reach an MCP server."""


@dataclass(frozen=True)
class Kind:
    id: str
    find: Callable[[Path], list[Entry]]
    """What a folder holds. Raises SourceError when there is nothing of this kind in it."""


_kinds: dict[str, Kind] = {}


def register(kind: Kind) -> None:
    _kinds[kind.id] = kind


def _kind(kind: str) -> Kind:
    if found := _kinds.get(kind):
        return found
    raise SourceError(f"There is no catalog of {kind}")


class Held(BaseModel):
    """An update that waits for a person."""

    commit: str
    ref: str
    why: str


class Plan(BaseModel):
    """What installing would add, to be read before it is done."""

    kind: str
    name: str
    address: str
    ref: str
    commit: str
    licence: str
    entries: list[Entry]
    files: int
    bytes: int
    hash: str
    installed_commit: str | None


class Item(BaseModel):
    kind: str
    name: str
    address: str
    ref: str
    commit: str
    licence: str
    entries: list[Entry]
    off: list[str]
    """Entries a person switched off."""
    pinned: bool
    """Left as it is: no updates."""
    state: Literal["ready", "changed"]
    """"changed": its files are not the ones installed, so nothing of it is used."""
    previous_commit: str | None
    reviewed: bool = True
    """Whether a person or the review read these files before they came into use."""
    held: Held | None
    error: str | None
    """Why the last update did not happen."""


Outcome = Literal["current", "updated", "held", "pinned", "failed"]


Review = Callable[[str], str | None]
"""Reads what an update changes. "" lets it in, other text says what is wrong with it, and None
means there is nothing to review with."""

_reviews: dict[Path, Review] = {}


def set_review(data_dir: Path, review: Review) -> None:
    _reviews[data_dir] = review


REVIEW_CHARS = 60_000


def changes(before: Path, after: Path) -> str:
    """What an update changes, as the review reads it. Raises SourceError when that is more
    than can be read in one go, since a part of it would pass for the whole."""
    old, new = _digest(before)[1], _digest(after)[1]
    parts = [f"removed: {name}" for name in sorted(old.keys() - new.keys())]
    for name in sorted(n for n in new if old.get(n) != new[n]):
        try:
            text = (after / name).read_text(encoding="utf-8")
            was = (before / name).read_text(encoding="utf-8") if name in old else ""
        except UnicodeDecodeError:
            parts.append(f"changed, not text: {name}")
            continue
        lines = difflib.unified_diff(was.splitlines(), text.splitlines(), name, name, lineterm="")
        parts.append("\n".join(lines))
    out = "\n".join(parts)
    if len(out) > REVIEW_CHARS:
        raise SourceError("The update is too large to review: look at it yourself")
    return out


def folder(data_dir: Path) -> Path:
    return data_dir / "catalog"


def _files(data_dir: Path, kind: str, name: str) -> Path:
    return folder(data_dir) / kind / name


def _before(data_dir: Path, kind: str, name: str) -> Path:
    return folder(data_dir) / kind / f"{name}.previous"


def _record_file(data_dir: Path, kind: str, name: str) -> Path:
    return folder(data_dir) / kind / f"{name}.json"


def _record(data_dir: Path, kind: str, name: str) -> dict | None:
    if not re.fullmatch(NAME, name) or not re.fullmatch(NAME, kind):
        return None
    try:
        return json.loads(_record_file(data_dir, kind, name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _known(data_dir: Path, kind: str, name: str) -> dict:
    if record := _record(data_dir, kind, name):
        return record
    raise SourceError(f"{name} is not installed")


def _save(data_dir: Path, record: dict) -> None:
    path = _record_file(data_dir, record["kind"], record["name"])
    part = path.with_suffix(".tmp")
    part.write_text(json.dumps(record, indent=2), encoding="utf-8")
    part.replace(path)


def _digest(root: Path) -> tuple[str, dict[str, str], int]:
    return sources.digest(root, "catalog item", MAX_FILES, MAX_BYTES)


def _licence(root: Path) -> tuple[str, str]:
    """(the first line of its licence file or "unknown", a hash of all its licence files)."""
    found = sorted(p for p in root.iterdir() if p.is_file() and LICENCE_FILE.fullmatch(p.name))
    whole = hashlib.sha256()
    for path in found:
        whole.update(path.read_bytes())
    for path in found:
        if not path.name.upper().startswith("NOTICE"):
            text = path.read_text(encoding="utf-8", errors="replace")
            if first := next((line.strip() for line in text.splitlines() if line.strip()), None):
                return first[:100], whole.hexdigest()
    return "unknown", whole.hexdigest()


def _name_from(address: str) -> str:
    last = re.split(r"[/\\:]", address.rstrip("/\\"))[-1].removesuffix(".git")
    return re.sub(r"[^a-z0-9]+", "-", last.lower()).strip("-")[:64]


LEFT_OUT = shutil.ignore_patterns(".git", "node_modules", "__pycache__", ".venv")


def _plain_folder(address: str) -> bool:
    """A folder on the server that is not a Git repository: taken as it is."""
    path = Path(address)
    return path.is_absolute() and path.is_dir() and not (path / ".git").exists()


def _latest(data_dir: Path, record: dict) -> tuple[str, str]:
    """(commit, ref) of what the source holds now. A plain folder's commit is its hash."""
    address = record["address"]
    if not _plain_folder(address):
        return sources.latest(address, record["ref"], folder(data_dir))
    copy = folder(data_dir) / ".updating"
    sources.remove(copy)
    shutil.copytree(address, copy / "files", ignore=LEFT_OUT, symlinks=True)
    return _digest(copy / "files")[0], ""


def _stage(staging: Path, kind: str, name: str, address: str, ref: str) -> dict:
    """What `ref` holds, fetched into `staging` and read."""
    sources.remove(staging)
    staging.mkdir(parents=True)
    root = staging / "files"
    if _plain_folder(address):
        shutil.copytree(address, root, ignore=LEFT_OUT, symlinks=True)
        commit = ref = ""
    else:
        commit, ref = sources.fetch(address, ref, root, branches=True)
    digest, files, size = _digest(root)
    commit = commit or digest
    licence, licence_hash = _licence(root)
    return {
        "kind": kind,
        "name": name,
        "address": address,
        "ref": ref,
        "commit": commit,
        "hash": digest,
        "files": len(files),
        "bytes": size,
        "licence": licence,
        "licence_hash": licence_hash,
        "entries": [entry.model_dump() for entry in _kind(kind).find(root)],
    }


def _free(data_dir: Path, kind: str, name: str, address: str) -> None:
    before = _record(data_dir, kind, name)
    if before and before["address"] != address:
        raise SourceError(f"{name} is already installed from {before['address']}")


def inspect(data_dir: Path, kind: str, address: str, ref: str = "", name: str = "") -> Plan:
    """Fetches an item to one side and says what it is. `install` takes it from there."""
    _kind(kind)
    name = name or _name_from(address)
    if not re.fullmatch(NAME, name):
        raise SourceError("Give it a name of lower-case letters, digits and dashes")
    with _lock:
        _free(data_dir, kind, name, address)
        staging = folder(data_dir) / ".staging"
        found = _stage(staging, kind, name, address, ref)
        (staging / "plan.json").write_text(json.dumps(found), encoding="utf-8")
        before = _record(data_dir, kind, name)
        return Plan(**found, installed_commit=before["commit"] if before else None)


def _put(data_dir: Path, staged: Path, found: dict, reviewed: bool = True) -> None:
    """The staged files take the place of the ones there, which are kept."""
    kind, name = found["kind"], found["name"]
    target, previous = _files(data_dir, kind, name), _before(data_dir, kind, name)
    before = _record(data_dir, kind, name) or {}
    target.parent.mkdir(parents=True, exist_ok=True)
    kept = None
    sources.remove(previous)
    if before and target.is_dir():
        target.rename(previous)
        kept = {key: before[key] for key in _VERSIONED}
    else:
        sources.remove(target)
    (staged / "files").rename(target)
    _save(
        data_dir,
        {
            **found,
            "off": before.get("off", []),
            "pinned": before.get("pinned", False),
            "previous": kept,
            "reviewed": reviewed,
            "held": None,
            "error": None,
            "installed_at": datetime.now(UTC).isoformat(timespec="seconds"),
        },
    )
    sources.remove(staged)


_VERSIONED = (
    "ref",
    "commit",
    "hash",
    "files",
    "bytes",
    "licence",
    "licence_hash",
    "entries",
)
"""What of a record belongs to one version of the files."""


def install(data_dir: Path, digest: str) -> Item:
    """Puts in the inspected item whose files have this hash."""
    with _lock:
        staging = folder(data_dir) / ".staging"
        try:
            found = json.loads((staging / "plan.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            found = None
        if not found or found["hash"] != digest or _digest(staging / "files")[0] != digest:
            raise SourceError("Look at it again: what you saw is no longer there")
        _free(data_dir, found["kind"], found["name"], found["address"])
        _put(data_dir, staging, found)
        return _item(data_dir, _known(data_dir, found["kind"], found["name"]))


def _item(data_dir: Path, record: dict) -> Item:
    try:
        ready = _digest(_files(data_dir, record["kind"], record["name"]))[0] == record["hash"]
    except (SourceError, OSError):
        ready = False
    previous = record.get("previous")
    shown = {key: record[key] for key in Item.model_fields if key in record}
    return Item(
        **shown,
        state="ready" if ready else "changed",
        previous_commit=previous["commit"] if previous else None,
    )


def _records(data_dir: Path, kind: str) -> list[dict]:
    root = folder(data_dir) / kind
    paths = sorted(root.glob("*.json")) if root.is_dir() else []
    return [record for path in paths if (record := _record(data_dir, kind, path.stem))]


def items(data_dir: Path) -> list[Item]:
    return [_item(data_dir, r) for kind in sorted(_kinds) for r in _records(data_dir, kind)]


def entries(data_dir: Path, type: str) -> list[tuple[str, Entry, Path]]:
    """(item, entry, its folder) of each switched-on entry of this type, of items as installed."""
    out = []
    root = folder(data_dir)
    kinds = sorted(p.name for p in root.iterdir() if p.is_dir()) if root.is_dir() else []
    for kind in kinds:
        for record in _records(data_dir, kind):
            wanted = [e for e in record["entries"] if e.get("type", "skill") == type]
            if not wanted:
                continue
            item = _item(data_dir, record)
            if item.state != "ready":
                continue
            files = _files(data_dir, kind, item.name)
            out += [
                (item.name, e, files / e.path)
                for e in item.entries
                if e.type == type and e.name not in item.off
            ]
    return out


def update(data_dir: Path, kind: str, name: str) -> Outcome:
    """Brings an item to what its `ref` stands for now. The person's consent was given when it
    was installed; only a changed licence asks for it again."""
    with _lock:
        record = _known(data_dir, kind, name)
        if record["pinned"]:
            return "pinned"
        staging = folder(data_dir) / ".updating"
        try:
            commit, ref = _latest(data_dir, record)
            if commit == record["commit"]:
                if record["held"] or record["error"]:
                    _save(data_dir, {**record, "held": None, "error": None})
                return "current"
            found = _stage(staging, kind, name, record["address"], ref)
            why, reviewed = "", False
            if found["licence_hash"] != record["licence_hash"]:
                why = "The licence changed"
            elif review := _reviews.get(data_dir):
                current = _files(data_dir, kind, name)
                try:
                    verdict = review(changes(current, staging / "files"))
                except SourceError as exc:
                    verdict = str(exc)
                except Exception as exc:
                    log.warning("the review of %s %s failed", kind, name, exc_info=True)
                    raise SourceError("The review could not run") from exc
                why, reviewed = verdict or "", verdict == ""
            if why:
                held = {"commit": found["commit"], "ref": ref, "why": why[:500]}
                _save(data_dir, {**record, "held": held, "error": None})
                return "held"
            _put(data_dir, staging, found, reviewed)
            return "updated"
        except (SourceError, OSError) as exc:
            _save(data_dir, {**record, "error": str(exc)})
            return "failed"
        finally:
            sources.remove(staging)


def update_all(data_dir: Path) -> list[tuple[str, str, Outcome]]:
    """(kind, name, outcome) of every installed item."""
    out = []
    for kind in sorted(_kinds):
        for record in _records(data_dir, kind):
            try:
                out.append((kind, record["name"], update(data_dir, kind, record["name"])))
            except Exception:
                log.exception("couldn't update %s %s", kind, record["name"])
                out.append((kind, record["name"], "failed"))
    return out


def rollback(data_dir: Path, kind: str, name: str) -> None:
    """Goes back to the files from before the last update, and stays there."""
    with _lock:
        record = _known(data_dir, kind, name)
        target, previous = _files(data_dir, kind, name), _before(data_dir, kind, name)
        if not record["previous"] or not previous.is_dir():
            raise SourceError("There is nothing to go back to")
        aside = folder(data_dir) / ".updating"
        sources.remove(aside)
        target.rename(aside)
        previous.rename(target)
        aside.rename(previous)
        now = {key: record[key] for key in _VERSIONED}
        _save(data_dir, {**record, **record["previous"], "previous": now, "pinned": True})


def configure(
    data_dir: Path,
    kind: str,
    name: str,
    *,
    pinned: bool | None = None,
    off: list[str] | None = None,
) -> None:
    with _lock:
        record = _known(data_dir, kind, name)
        if pinned is not None:
            record["pinned"] = pinned
        if off is not None:
            record["off"] = sorted(set(off))
        _save(data_dir, record)


EXPORT_MARK = ".from-catalog"
"""Marks a folder as a copy this app made, which it may replace or take away."""


def export(data_dir: Path, into: Path) -> tuple[list[str], list[str]]:
    """Copies the switched-on skills into an agent's skills folder, and takes away the copies of
    skills that are no longer there. A folder the app did not make is never touched. Returns
    (the names written, the names left alone)."""
    wanted: dict[str, Path] = {}
    for item, entry, files in entries(data_dir, "skill"):
        wanted[f"{item}-{entry.name}"[:64] if entry.name in wanted else entry.name] = files
    into.mkdir(parents=True, exist_ok=True)
    for old in into.iterdir():
        if old.is_dir() and (old / EXPORT_MARK).is_file():
            sources.remove(old)
    written, kept = [], []
    for name, files in sorted(wanted.items()):
        target = into / name
        if target.exists() or target.is_symlink():
            kept.append(name)
            continue
        shutil.copytree(files, target, ignore=LEFT_OUT)
        (target / EXPORT_MARK).write_text("Written by the catalog. It will be overwritten.\n")
        written.append(name)
    return written, kept


def remove(data_dir: Path, kind: str, name: str) -> None:
    with _lock:
        _known(data_dir, kind, name)
        sources.remove(_files(data_dir, kind, name))
        sources.remove(_before(data_dir, kind, name))
        _record_file(data_dir, kind, name).unlink()
