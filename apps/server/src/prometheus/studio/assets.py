"""Asset library operations, shared by the API and the assistant's tools."""

import json
import os
import re
from pathlib import Path
from typing import Any

from prometheus.studio import commands, market_keys, phone, qr
from prometheus.studio.pipeline import PipelineError, run_json
from prometheus.studio.projects import Project
from prometheus.studio.runs import RunStore

ASSET_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
VERSION = re.compile(r"^v\d{4,}$")
STAGE = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,63}$")
PIPELINE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
PARAM = re.compile(r"^[a-z][a-z0-9_.]{0,63}$")
PARAM_LIMIT = 20_000
TEXTURE = re.compile(r"^[A-Za-z0-9_-]+(:(1k|2k|4k|8k))?$")
SLOW = 1900
"""Seconds for a command that runs Blender."""


def check(pattern: re.Pattern[str], value: str, what: str) -> str:
    # Also keeps a value from being read as an option: none of these may start with "-".
    if not pattern.fullmatch(value):
        raise ValueError(f"Bad {what}: {value[:80]!r}")
    return value


def param_args(params: dict[str, Any]) -> list[str]:
    args: list[str] = []
    for name, value in params.items():
        check(PARAM, name, "parameter name")
        if value is None or value == "":
            continue
        text = str(value).lower() if isinstance(value, bool) else str(value)
        if len(text) > PARAM_LIMIT:
            raise ValueError(f"{name} is too long")
        args.append(f"--param={name}={text}")
    return args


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


NOTE = re.compile(r"^n\d{1,6}$")
CHANGE_STAGE = "change"
"""The stage that runs an agent's Blender script. Only a person approves it (ADR 0008)."""
PERSON_STAGES = (CHANGE_STAGE, "download")
"""Gates only a person opens: running a script, and fetching a model from a marketplace."""
MARKET_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def notes(project: Project, asset_id: str) -> list:
    return run_json(project, "asset", "note", "list", check(ASSET_ID, asset_id, "asset id"))


def add_note(
    project: Project, asset_id: str, version: str, text: str, point: list[float] | None, by: str
) -> dict:
    args = [
        check(ASSET_ID, asset_id, "asset id"),
        f"--version={check(VERSION, version, 'version')}",
        f"--text={text}",
        f"--by={by}",
    ]
    if point:
        args.append("--point=" + ",".join(str(float(v)) for v in point))
    return run_json(project, "asset", "note", "add", *args)


def reply_note(project: Project, asset_id: str, note_id: str, text: str, by: str) -> dict:
    ids = [check(ASSET_ID, asset_id, "asset id"), check(NOTE, note_id, "note id")]
    return run_json(project, "asset", "note", "reply", *ids, f"--text={text}", f"--by={by}")


def set_note(project: Project, asset_id: str, note_id: str, status: str) -> dict:
    ids = [check(ASSET_ID, asset_id, "asset id"), check(NOTE, note_id, "note id")]
    if status not in ("open", "done", "declined"):
        raise ValueError("status is open, done or declined")
    return run_json(project, "asset", "note", "set", *ids, status)


def _checked_script(script: str, textures: list[str] | None) -> str:
    """Refused now, to the one who wrote it, and not after a person has approved it. Returns
    the textures parameter."""
    try:
        compile(script, "script", "exec")
    except SyntaxError as exc:
        raise ValueError(f"The script does not parse, line {exc.lineno}: {exc.msg}") from None
    for wanted in textures or []:
        if not TEXTURE.fullmatch(wanted):
            raise ValueError(f"Bad texture {wanted[:80]!r}: an id from search_polyhaven, as id:1k")
    return ",".join(textures or [])


def change(
    runs: RunStore,
    project: Project,
    asset_id: str,
    version: str,
    script: str,
    note_ids: list[str],
    textures: list[str] | None = None,
) -> dict:
    """Queue a change as a new version. It stops for a person before the script runs."""
    params: dict[str, Any] = {
        "change_version": check(VERSION, version, "version"),
        "script": script,
        "notes": ",".join(check(NOTE, n, "note id") for n in note_ids),
    }
    params["engine"] = show(project, asset_id)["engine"]
    params["textures"] = _checked_script(script, textures)
    base = show(project, asset_id, version)["params"]
    params |= {k: base.get(k) for k in ("max_triangles", "max_texture_px")}
    return start_run(runs, project, asset_id, "change-3d", params)


def create_model(
    runs: RunStore, project: Project, asset_id: str, script: str, textures: list[str] | None
) -> dict:
    """Queue a new model built by a script. It stops for a person before the script runs."""
    params = {"script": script, "textures": _checked_script(script, textures)}
    params["engine"] = show(project, asset_id)["engine"]
    return start_run(runs, project, asset_id, "create-3d", params)


def check_version(
    project: Project, asset_id: str, version: str, kind: str, process: str = "fdm"
) -> dict:
    args = [check(ASSET_ID, asset_id, "asset id"), check(VERSION, version, "version")]
    options = [
        f"--kind={check(PIPELINE, kind, 'check')}",
        f"--process={check(PIPELINE, process, 'process')}",
    ]
    return run_json(project, "asset", "check", *args, *options, timeout=SLOW)


def project_photo(
    runs: RunStore,
    project: Project,
    asset_id: str,
    version: str,
    azimuth: float = 0.0,
    elevation: float = 0.0,
) -> dict:
    """Put the reference picture's own detail on a version, kept as a new version."""
    args = [check(ASSET_ID, asset_id, "asset id"), check(VERSION, version, "version")]
    options = [f"--azimuth={float(azimuth)}", f"--elevation={float(elevation)}"]
    out = run_json(project, "asset", "check", *args, "--kind=projection", *options, timeout=SLOW)
    params = {"path": out["report"]["model"], "engine": show(project, asset_id)["engine"]}
    run = start_run(runs, project, asset_id, "copy-3d", params)
    return run | {"warnings": out["report"].get("warnings") or []}


def convert(project: Project, asset_id: str, version: str, to: str) -> dict:
    args = [check(ASSET_ID, asset_id, "asset id"), check(VERSION, version, "version")]
    return run_json(
        project, "asset", "convert", *args, f"--to={check(PIPELINE, to, 'format')}", timeout=SLOW
    )


def phone_link(project: Project, asset_id: str, version: str) -> dict:
    """A QR code to this version in AR, served on the local network for a while."""
    glb = Path(convert(project, asset_id, version, "glb")["path"])
    try:
        usdz = Path(convert(project, asset_id, version, "usdz")["path"])
    except PipelineError:
        usdz = None  # Android still works without it
    files = {"glb": glb} | ({"usdz": usdz} if usdz else {})
    out = phone.SHARE.link(show(project, asset_id)["name"], files)
    return out | {"qr": qr.svg(out["url"])}


def reference(project: Project, asset_id: str) -> Path | None:
    check(ASSET_ID, asset_id, "asset id")
    found = sorted((project.library / asset_id).glob("reference.*"))
    return found[0] if found else None


def set_reference(project: Project, asset_id: str, source: Path) -> dict:
    return run_json(
        project, "asset", "reference", check(ASSET_ID, asset_id, "asset id"), str(source)
    )


def note_shot(project: Project, asset_id: str, note_id: str) -> Path | None:
    check(ASSET_ID, asset_id, "asset id")
    path = project.library / asset_id / "note-shots" / f"{check(NOTE, note_id, 'note id')}.png"
    return path if path.is_file() else None


def set_note_shot(project: Project, asset_id: str, note_id: str, source: Path) -> dict:
    ids = [check(ASSET_ID, asset_id, "asset id"), check(NOTE, note_id, "note id")]
    return run_json(project, "asset", "note", "shot", *ids, str(source))


def made_file(project: Project, asset_id: str, version: str, area: str, name: str) -> Path | None:
    """A file a check (`reviews`) or a conversion (`outputs`) wrote for one version."""
    check(ASSET_ID, asset_id, "asset id")
    root = (project.library / asset_id / area / check(VERSION, version, "version")).resolve()
    path = (root / name).resolve()
    return path if path.is_relative_to(root) and path.is_file() else None


def project_models(project: Project) -> list[dict]:
    """GLB files already in the project folder, outside Apollo's own."""
    if not project.folder:
        return []
    root, found = project.folder.resolve(), []
    for folder, names, files in os.walk(root):
        names[:] = [
            n for n in names if n not in ("apollo", "node_modules") and not n.startswith(".")
        ]
        for name in files:
            path = Path(folder) / name
            if name.lower().endswith(".glb") and path.resolve().is_relative_to(root):
                found.append(
                    {"path": path.relative_to(root).as_posix(), "bytes": path.stat().st_size}
                )
        if len(found) >= 200:
            break
    return sorted(found, key=lambda f: f["path"])[:200]


def import_model(runs: RunStore, project: Project, path: str, name: str, category: str) -> dict:
    """Make an asset from a model already in the project. The file is copied, never moved."""
    if path not in {m["path"] for m in project_models(project)}:
        raise ValueError(f"{path} is not a model in this project")
    record = create(project, name, category, "godot", "")
    params = {"path": str(project.folder / path), "engine": record["engine"]}
    run = start_run(runs, project, record["id"], "copy-3d", params)
    return {"asset_id": record["id"], "run_id": run["id"]}


def from_market(
    runs: RunStore, project: Project, source: str, model_id: str, name: str, category: str
) -> dict:
    """An asset from a marketplace model. The run stops before the download, for a person."""
    if source not in market_keys.MARKETS:
        raise ValueError(f"source is one of {', '.join(market_keys.MARKETS)}")
    params = {"source": source, "model_id": check(MARKET_ID, model_id, "model id")}
    record = create(project, name, category, "godot", "")
    params["engine"] = record["engine"]
    run = start_run(runs, project, record["id"], "market-3d", params)
    return {"asset_id": record["id"], "run_id": run["id"]}


def search_market(data_dir: Path, project: Project, source: str, query: str) -> list:
    if source not in market_keys.MARKETS:
        raise ValueError(f"source is one of {', '.join(market_keys.MARKETS)}")
    args = ["market", "search", f"--source={source}", f"--query={query[:100]}"]
    return run_json(project, *args, env=market_keys.env(data_dir))["results"]


def duplicate(runs: RunStore, project: Project, asset_id: str, version: str, name: str) -> dict:
    """A new asset that starts as a copy of one version: the base of a variation."""
    source = show(project, asset_id)
    check(VERSION, version, "version")
    record = create(project, name, source["category"], source["engine"], source.get("brief", ""))
    params = {"from_asset": asset_id, "from_version": version, "engine": record["engine"]}
    run = start_run(runs, project, record["id"], "copy-3d", params)
    return {"asset_id": record["id"], "run_id": run["id"]}


def finishes(runs: RunStore, project: Project, asset_id: str, version: str, wanted: list) -> dict:
    params = {"change_version": check(VERSION, version, "version"), "finishes": json.dumps(wanted)}
    params["engine"] = show(project, asset_id)["engine"]
    return start_run(runs, project, asset_id, "finishes-3d", params)


def decide(
    project: Project, asset_id: str, version: str, stage: str, approve: bool, note: str
) -> dict:
    return run_json(
        project,
        "asset",
        "approve",
        check(ASSET_ID, asset_id, "asset id"),
        check(VERSION, version, "version"),
        check(STAGE, stage, "stage"),
        "--approve" if approve else "--reject",
        f"--note={note}",
    )


def plan(project: Project, pipeline: str, params: dict[str, Any]) -> dict:
    """A plan that can't run comes back as {ok: false, error}, not as an exception."""
    check(PIPELINE, pipeline, "pipeline")
    try:
        return run_json(project, "pipeline", "plan", pipeline, *param_args(params))
    except PipelineError as exc:
        return {"ok": False, "error": str(exc)}


def start_run(
    runs: RunStore,
    project: Project,
    asset_id: str,
    pipeline: str,
    params: dict[str, Any],
    from_version: str | None = None,
    allow_remote: bool = False,
) -> dict:
    args = [
        "asset",
        "run",
        check(ASSET_ID, asset_id, "asset id"),
        f"--pipeline={check(PIPELINE, pipeline, 'pipeline')}",
        *param_args(params),
    ]
    if from_version:
        args.append(f"--from-version={check(VERSION, from_version, 'version')}")
    if allow_remote:
        args.append("--allow-remote")
    return runs.start(project, args, ["asset", "run"])


def resume(runs: RunStore, project: Project, asset_id: str, version: str) -> dict:
    args = [
        "asset",
        "resume",
        check(ASSET_ID, asset_id, "asset id"),
        check(VERSION, version, "version"),
    ]
    return runs.start(project, args, ["asset", "resume"])


def continue_after_gates(
    runs: RunStore, project: Project, asset_id: str, version: str
) -> dict | None:
    """Resume a paused version once nothing on it waits for a person."""
    record = show(project, asset_id, version)
    waiting = any(a.get("state") == "pending" for a in record.get("approvals", []))
    if record.get("status") != "awaiting-approval" or waiting:
        return None
    return resume(runs, project, asset_id, version)


def version_file(project: Project, asset_id: str, version: str, relative: str) -> Path | None:
    """A file inside one version's folder, links followed, or None."""
    check(ASSET_ID, asset_id, "asset id")
    check(VERSION, version, "version")
    base = (project.library / asset_id / version).resolve()
    if "\0" in relative:
        return None
    target = (base / relative).resolve()
    return target if target.is_relative_to(base) and target.is_file() else None


def start_command(
    runs: RunStore, project: Project, path: list[str], values: dict[str, str | bool]
) -> dict:
    command = commands.find(commands.tree(project), path)
    return runs.start(project, commands.build_args(command, values), command["path"])
