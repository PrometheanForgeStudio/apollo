"""The folders the browser may read: source assets, and the game repository's docs and manifests."""

from pathlib import Path

from prometheus.studio.projects import Project

SOURCE = "source-assets"
REPO_FOLDERS = ("docs", "tools/manifests", "unreal/game/Saved/Screenshots")
KINDS = {
    "image": "png jpg jpeg webp gif svg",
    "model": "glb gltf",
    "audio": "wav mp3 ogg flac",
    "video": "mp4 webm mov",
    "markdown": "md",
    "json": "json",
    "text": "txt log py csv ink yaml yml ini sh",
}
_BY_SUFFIX = {f".{ext}": kind for kind, exts in KINDS.items() for ext in exts.split()}


def kind(name: str) -> str:
    return _BY_SUFFIX.get(Path(name).suffix.lower(), "other")


def roots(project: Project) -> dict[str, Path]:
    found = {SOURCE: project.source_assets}
    if project.repo_root:
        found |= {name: project.repo_root / name for name in REPO_FOLDERS}
    return found


def resolve(project: Project, relative: str) -> Path | None:
    """The file or folder a path names, or None if it leaves the readable folders.

    Links are followed first, so one pointing outside is refused too.
    """
    if not relative or "\0" in relative:
        return None
    for name, root in roots(project).items():
        if relative == name or relative.startswith(f"{name}/"):
            base = root.resolve()
            target = (base / relative[len(name) + 1 :]).resolve()
            return target if target.is_relative_to(base) and target.exists() else None
    return None


def browse(project: Project, relative: str) -> list[dict] | None:
    if not relative:
        return [
            {"name": name, "path": name, "kind": "dir", "size": 0}
            for name, root in roots(project).items()
            if root.is_dir()
        ]
    folder = resolve(project, relative)
    if folder is None or not folder.is_dir():
        return None
    entries = []
    for child in folder.iterdir():
        if child.name.startswith(".") or child.name == "__pycache__":
            continue
        try:
            is_dir, size = child.is_dir(), child.stat().st_size
        except OSError:
            continue
        entries.append(
            {
                "name": child.name,
                "path": f"{relative}/{child.name}",
                "kind": "dir" if is_dir else kind(child.name),
                "size": 0 if is_dir else size,
            }
        )
    return sorted(entries, key=lambda e: (e["kind"] != "dir", e["name"].lower()))
