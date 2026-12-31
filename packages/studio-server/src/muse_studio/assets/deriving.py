"""Assets and versions made from something that exists: another asset, a model file,
a marketplace model or the reference picture."""

import json

from hephaestus_server.asset_runs import start_run
from hephaestus_server.process import run_json
from hephaestus_server.runs import RunStore
from muse_studio.assets.ids import ASSET_ID, NOTE, VERSION, check
from muse_studio.assets.library import create, show
from muse_studio.assets.models import project_models
from muse_studio.assets.processing import check_version
from muse_studio.host import host
from muse_studio.projects import Project


def project_photo(
    runs: RunStore,
    project: Project,
    asset_id: str,
    version: str,
    azimuth: float = 0.0,
    elevation: float = 0.0,
    exclude: list[str] | None = None,
    erase_stencil: list[str] | None = None,
    facing: float | None = None,
) -> dict:
    """Put the reference picture's own detail on a version, kept as a new version."""
    out = check_version(
        project,
        asset_id,
        version,
        "projection",
        azimuth=azimuth,
        elevation=elevation,
        options_in={"exclude": exclude, "erase_stencil": erase_stencil, "facing": facing},
    )
    params = {"path": out["report"]["model"], "engine": show(project, asset_id)["engine"]}
    run = start_run(runs, project, asset_id, "copy-3d", params)
    return run | {"warnings": out["report"].get("warnings") or [], "images": out["images"]}


def import_model(
    runs: RunStore,
    project: Project,
    path: str,
    name: str,
    category: str,
    asset_id: str = "",
    version: str = "",
    note_ids: list[str] | None = None,
    max_triangles: int | None = None,
) -> dict:
    """Make an asset from a model already in the project, or with `asset_id` a new version of that
    asset. The file is copied, never moved."""
    if path not in {m["path"] for m in project_models(project)}:
        raise ValueError(f"{path} is not a model in this project")
    if asset_id:
        record = {**show(project, check(ASSET_ID, asset_id, "asset id")), "id": asset_id}
    else:
        record = create(project, name, category, host().targets[0], "")
    params = {"path": str(project.folder / path), "engine": record["engine"]}
    if version:
        if not asset_id:
            raise ValueError("a version needs its asset_id")
        params["base_version"] = check(VERSION, version, "version")
        show(project, asset_id, version)
    if note_ids:
        params["notes"] = ",".join(check(NOTE, n, "note id") for n in note_ids)
    if max_triangles:
        params["max_triangles"] = int(max_triangles)
    run = start_run(runs, project, record["id"], "copy-3d", params)
    return {"asset_id": record["id"], "run_id": run["id"]}


def duplicate(runs: RunStore, project: Project, asset_id: str, version: str, name: str) -> dict:
    """A new asset that starts as a copy of one version: the base of a variation."""
    source = show(project, asset_id)
    check(VERSION, version, "version")
    record = create(project, name, source["category"], source["engine"], source.get("brief", ""))
    params = {"from_asset": asset_id, "from_version": version, "engine": record["engine"]}
    run = start_run(runs, project, record["id"], "copy-3d", params)
    return {"asset_id": record["id"], "run_id": run["id"]}


VARIATION_LIMIT = 12


def make_variations(
    runs: RunStore,
    project: Project,
    asset_id: str,
    version: str,
    wanted: list[dict],
    copy_notes: bool = True,
) -> list[dict]:
    """New assets that start as copies of one version, each with what should be different about it
    pinned as its first note."""
    source = show(project, asset_id)
    check(VERSION, version, "version")
    if version not in source["versions"]:
        raise ValueError(f"No version {version}. {asset_id} has {', '.join(source['versions'])}")
    if not 1 <= len(wanted) <= VARIATION_LIMIT:
        raise ValueError(f"give 1 to {VARIATION_LIMIT} variations")
    if not all(isinstance(v, dict) and str(v.get("name") or "").strip() for v in wanted):
        raise ValueError("each variation needs a name, and may say what to change")
    made = []
    for variation in wanted:
        record = create(
            project,
            str(variation["name"]).strip(),
            source["category"],
            source["engine"],
            source.get("brief", ""),
        )
        # Before the copy starts: the run writes the same asset file.
        args = [record["id"], f"--from-asset={asset_id}", f"--from-version={version}"]
        args.append(f"--change={str(variation.get('change') or '')[:4000]}")
        if copy_notes:
            args.append("--copy-notes")
        run_json(project, "asset", "derive", *args)
        params = {"from_asset": asset_id, "from_version": version, "engine": record["engine"]}
        run = start_run(runs, project, record["id"], "copy-3d", params)
        made.append({"asset_id": record["id"], "name": record["name"], "run_id": run["id"]})
    return made


def finishes(runs: RunStore, project: Project, asset_id: str, version: str, wanted: list) -> dict:
    params = {"change_version": check(VERSION, version, "version"), "finishes": json.dumps(wanted)}
    params["engine"] = show(project, asset_id)["engine"]
    return start_run(runs, project, asset_id, "finishes-3d", params)
