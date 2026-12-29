"""The library's assets: their details, logs, batches and files."""

import json
from pathlib import Path

from prometheus.studio.assets.ids import ASSET_ID, VERSION, check, json_arg
from prometheus.studio.pipeline import run_json
from prometheus.studio.projects import Project


def list_assets(project: Project) -> dict:
    return run_json(project, "asset", "list")


def show(project: Project, asset_id: str, version: str | None = None) -> dict:
    args = ["asset", "show", check(ASSET_ID, asset_id, "asset id")]
    if version:
        args.append(f"--version={check(VERSION, version, 'version')}")
    return run_json(project, *args)


def create(project: Project, name: str, category: str, engine: str, brief: str) -> dict:
    if name.startswith("-"):
        raise ValueError("A name can't start with a dash")
    options = [f"--category={category}", f"--engine={engine}", f"--brief={brief}"]
    return run_json(project, "asset", "new", name, *options)


def set_details(project: Project, asset_id: str, changes: dict) -> dict:
    ids = [check(ASSET_ID, asset_id, "asset id")]
    return run_json(project, "asset", "set", *ids, f"--changes={json_arg(changes)}")


def defaults(project: Project, changes: dict | None = None) -> dict:
    """The target, tier and style of assets that say none of their own."""
    args = [] if changes is None else [f"--changes={json_arg(changes)}"]
    return run_json(project, "asset", "defaults", *args)


LOG_LIMIT = 200_000


def read_log(project: Project, asset_id: str) -> str:
    """The asset's production log: intent, assumptions, review rounds, where the work stands."""
    show(project, asset_id)
    path = project.library / asset_id / "log.md"
    return path.read_text("utf-8") if path.is_file() else ""


def add_to_log(project: Project, asset_id: str, text: str) -> str:
    old = read_log(project, asset_id)
    text = text.strip()
    if not text or len(old) + len(text) > LOG_LIMIT:
        raise ValueError("write something, and keep the log under 200000 characters")
    new = f"{old}{chr(10) if old else ''}{text}{chr(10)}"
    (project.library / asset_id / "log.md").write_text(new, "utf-8")
    return new


def reference(project: Project, asset_id: str) -> Path | None:
    check(ASSET_ID, asset_id, "asset id")
    found = sorted((project.library / asset_id).glob("reference.*"))
    return found[0] if found else None


def set_reference(project: Project, asset_id: str, source: Path) -> dict:
    return run_json(
        project, "asset", "reference", check(ASSET_ID, asset_id, "asset id"), str(source)
    )


def made_file(project: Project, asset_id: str, version: str, area: str, name: str) -> Path | None:
    """A file a check (`reviews`) or a conversion (`outputs`) wrote for one version."""
    check(ASSET_ID, asset_id, "asset id")
    root = (project.library / asset_id / area / check(VERSION, version, "version")).resolve()
    path = (root / name).resolve()
    return path if path.is_relative_to(root) and path.is_file() else None


def made(project: Project, asset_id: str, version: str) -> dict:
    """What has been made from a version and kept: converted files and the last reports."""
    check(ASSET_ID, asset_id, "asset id")
    check(VERSION, version, "version")
    root = project.library / asset_id
    outputs = root / "outputs" / version
    files = [
        {"name": p.name, "bytes": p.stat().st_size, "made": p.stat().st_mtime}
        for p in sorted(outputs.glob("*"))
        if p.is_file()
        and not p.name.startswith(("partial", "finish"))
        and p.name != "licence.json"
        and p.suffix not in (".log", ".json")
        and p.name != "rough.stl"
    ]
    reports = {}
    reviews = root / "reviews" / version
    kept = {"uv": "uv.json", "print": "print.json", "fidelity": "fidelity/fidelity.json"}
    for kind, name in kept.items():
        try:
            report = json.loads((reviews / name).read_text("utf-8"))
        except (OSError, ValueError):
            continue
        images = sorted(
            p.relative_to(reviews).as_posix() for p in (reviews / "fidelity").glob("*.png")
        )
        reports[kind] = {"report": report, "images": images if kind == "fidelity" else []}
    return {"files": files, "reports": reports}


def version_file(project: Project, asset_id: str, version: str, relative: str) -> Path | None:
    """A file inside one version's folder, links followed, or None."""
    check(ASSET_ID, asset_id, "asset id")
    check(VERSION, version, "version")
    base = (project.library / asset_id / version).resolve()
    if "\0" in relative:
        return None
    target = (base / relative).resolve()
    return target if target.is_relative_to(base) and target.is_file() else None


def new_batch(project: Project, spec: dict) -> dict:
    return run_json(project, "asset", "batch", "new", f"--spec={json_arg(spec)}")


def batches(project: Project) -> list:
    return run_json(project, "asset", "batch", "list")


def batch(project: Project, batch_id: str) -> dict:
    return run_json(project, "asset", "batch", "show", check(ASSET_ID, batch_id, "batch id"))
